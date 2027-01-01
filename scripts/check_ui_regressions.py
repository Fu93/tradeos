"""Browser/print checks for the mock TradeOS demo. Requires Playwright and pdftotext.

Run against a fresh local PAYPAL_MOCK=1 instance (never against a shared deployment):
    python scripts/check_ui_regressions.py http://127.0.0.1:8000
"""
from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def check(base: str, chromium: str | None = None) -> None:
    assert urlsplit(base).hostname in ("127.0.0.1", "localhost"), "Use a disposable local mock demo."
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        browser = p.chromium.launch(**({"executable_path": chromium} if chromium else {}))
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page_errors: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))

        page.goto(base)
        assert "MOCK mode" in page.locator(".status-line").inner_text()
        assert "simulate a PayPal order and capture" in page.locator("#pending").inner_text()

        # Verify the actual rendered Swagger labels, not just the CSS source.
        page.goto(f"{base}/api/docs")
        labels = page.locator("#swagger-ui .info .title small pre")
        labels.first.wait_for()
        assert labels.count() >= 2
        ratios = labels.evaluate_all("""els => {
          const c = document.createElement('canvas');
          c.width = c.height = 1;
          const ctx = c.getContext('2d');
          const lum = color => {
            ctx.clearRect(0, 0, 1, 1);
            ctx.fillStyle = color;
            ctx.fillRect(0, 0, 1, 1);
            const rgb = Array.from(ctx.getImageData(0, 0, 1, 1).data).slice(0, 3);
            return rgb.map(x => x / 255).map(x => x <= .04045 ? x / 12.92 :
              Math.pow((x + .055) / 1.055, 2.4)).reduce((sum, x, i) =>
              sum + x * [.2126, .7152, .0722][i], 0);
          };
          return els.map(e => {
            const pre = getComputedStyle(e);
            if (pre.backgroundColor !== 'rgba(0, 0, 0, 0)') return 0;
            const a = lum(pre.color), b = lum(getComputedStyle(e.parentElement).backgroundColor);
            return (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
          });
        }""")
        assert min(ratios) >= 4.5, ratios
        print(f"Swagger version label contrast: {ratios}")

        # Seed the actual agent and customer paths, not artificial DOM elements.
        page.goto(base)
        page.locator('form[action="/demo/fill-inbox"] button').click()
        page.get_by_role("link", name="Open the inbox").wait_for(timeout=30000)
        page.get_by_role("link", name="Open the inbox").click()
        page.locator(".inbox-grid .cell-chip.agent").first.wait_for()

        # A mock case yields a self-contained printable evidence report.
        page.goto(base)
        page.locator(".demo-actions > summary").click()
        page.locator('form[action="/demo/run/A"] button').click()
        approve = page.locator('form[action$="/approve"] button').first
        approve.wait_for()
        assert page.locator(".decision-checks li").count() == 5
        def check_decision_viewport(width: int, height: int, phase: str) -> None:
            # MediaQueryList change listeners apply on the next render cycle. Observe their
            # actual disclosure state and settle font/layout before measuring, without
            # scrolling the decision into view or hiding any overflowing element.
            page.wait_for_function("""() => {
              const rail = document.querySelector('[data-collapse-rail]');
              const mobile = [...document.querySelectorAll('[data-collapse-mobile]')];
              return rail && rail.open === (innerWidth > 800) &&
                mobile.every(e => e.open === (innerWidth > 640));
            }""")
            page.evaluate("""async () => {
              await document.fonts.ready;
              await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
              window.scrollTo(0, 0);
            }""")
            box = approve.bounding_box()
            layout = page.evaluate("""() => ({
              viewport: innerWidth, document: document.documentElement.scrollWidth,
              railOpen: document.querySelector('[data-collapse-rail]').open,
              railHeight: document.querySelector('[data-collapse-rail]').getBoundingClientRect().height,
              y: scrollY,
            })""")
            assert layout["y"] == 0, (width, phase, layout)
            assert box and box["y"] >= 0 and box["y"] + box["height"] <= height, (width, phase, box, layout)
            assert layout["document"] <= layout["viewport"], (width, phase, layout)
            print(f"Decision {width}px ({phase}): approval visible at {box['y'] + box['height']:.0f}px")

        for width, height in ((1440, 900), (1024, 900), (768, 900), (390, 844), (320, 844)):
            page.set_viewport_size({"width": width, "height": height})
            check_decision_viewport(width, height, "resize")
            page.reload()
            approve.wait_for()
            check_decision_viewport(width, height, "initial load")
        page.set_viewport_size({"width": 1440, "height": 900})
        check_decision_viewport(1440, 900, "resize back")
        page.locator('a[href="#timeline"]').click()
        assert page.locator("#timeline").is_visible()
        page.locator(".evidence-disclosure").filter(has=page.locator("#timeline")).locator("summary").first.click()
        page.evaluate("window.scrollTo(0, 0)")
        approve.click()
        page.locator(".result-card").get_by_text("Refund COMPLETED").first.wait_for()
        case_id = page.url.split("case=", 1)[1].split("#", 1)[0]
        page.goto(f"{base}/cases/{case_id}/evidence")
        assert "MOCK mode" in page.locator(".evidence-report").inner_text()
        page.emulate_media(media="print")
        assert not page.locator(".topbar").is_visible()
        assert not page.locator(".report-actions").is_visible()
        pdf = Path(tmp) / "evidence.pdf"
        page.pdf(path=pdf)
        printed = subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)
        assert "MOCK mode" in printed and "IDs are fake" in printed, printed[:600]
        assert "MOCK-" in printed and "REFUND_COMPLETED" in printed
        page.emulate_media(media="screen")
        print("Printed PDF preserves mock environment and transaction status.")

        # Case P is mock-only and produces a waiting refund for the fourth status style.
        pending = page.request.post(f"{base}/demo/run/P", headers={"Origin": base})
        assert pending.ok, pending.status
        page.goto(pending.url)
        page.locator('form[action$="/approve"] button').first.click()
        page.locator(".result-card").get_by_text("Refund PENDING at PayPal").first.wait_for()

        # Test all rendered status markers at desktop and the narrowest mobile viewport.
        page.goto(f"{base}/inbox")
        for status in ("needs_you", "closed", "agent", "waiting"):
            page.locator(f".inbox-grid .cell-chip.{status}").first.wait_for()
        page.locator(".inbox-grid .cell-chip").first.wait_for()
        for width in (1440, 390, 320):
            page.set_viewport_size({"width": width, "height": 900})
            chips = page.locator(".inbox-grid .cell-chip")
            assert chips.count() > 0
            rendered = chips.evaluate_all("""els => els.map(e => ({
              display: getComputedStyle(e).display,
              padding: getComputedStyle(e).paddingLeft,
              dot: getComputedStyle(e, '::before').width,
              dotHeight: getComputedStyle(e, '::before').height,
              dotColor: getComputedStyle(e, '::before').backgroundColor,
              text: e.textContent,
            }))""")
            assert all(c["display"] == "inline-flex" and c["padding"] == "0px"
                       and c["dot"] == "8px" and c["dotHeight"] == "8px"
                       and c["dotColor"] != "rgba(0, 0, 0, 0)" for c in rendered), rendered
            layout = page.evaluate("""() => ({
              viewport: innerWidth, document: document.documentElement.scrollWidth,
              nav: [...document.querySelectorAll('.mainnav a')].map(a => ({
                label: a.textContent, right: a.getBoundingClientRect().right,
              })),
            })""")
            assert layout["document"] <= layout["viewport"], layout
            assert all(a["right"] <= layout["viewport"] for a in layout["nav"]), layout
            print(f"Inbox {width}px: {len(rendered)} status markers render with dots.")
        assert not page_errors, page_errors
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("--chromium")
    args = parser.parse_args()
    check(args.base.rstrip("/"), args.chromium)
