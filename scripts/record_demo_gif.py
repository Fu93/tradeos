"""Record the README demo GIF from the decision-first dashboard.

    pip install playwright pillow && playwright install chromium
    PAYPAL_MOCK=1 uvicorn app.main:app --port 8000
    python scripts/record_demo_gif.py http://localhost:8000 docs/img/demo.gif

The sequence runs a safety-held message, an eligible return, merchant approval,
and an expired return. Each frame keeps the page header and status line, so the
recording shows whether it used the mock client or PayPal Sandbox.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

WIDTH, HEIGHT = 1280, 820
OUT_WIDTH = 960


def record(base: str, out: Path, chromium: str | None = None) -> int:
    from playwright.sync_api import sync_playwright

    frames: list[tuple[Path, int]] = []
    tmp = Path(tempfile.mkdtemp(prefix="tradeos-gif-"))

    def shot(page, ms: int, top_of: str) -> None:
        """Capture a page section under the real header and status line."""
        from PIL import Image

        path = tmp / f"{len(frames):02d}.png"
        header_h = round(
            page.locator(".demo-ribbon").bounding_box()["height"]
            + page.locator("header.topbar").bounding_box()["height"]
        )
        page.evaluate("window.scrollTo(0, 0)")
        full = tmp / "full.png"
        page.screenshot(path=str(full), full_page=True)
        top = page.locator(top_of).first.evaluate(
            "e => e.getBoundingClientRect().top + window.scrollY"
        )
        img = Image.open(full)
        start = max(header_h, int(top) - 24)
        body = img.crop((0, start, WIDTH, min(img.height, start + HEIGHT - header_h)))
        frame = Image.new("RGB", (WIDTH, header_h + body.height), "white")
        frame.paste(img.crop((0, 0, WIDTH, header_h)), (0, 0))
        frame.paste(body, (0, header_h))
        frame.save(path)
        frames.append((path, ms))

    with sync_playwright() as p:
        browser = p.chromium.launch(**({"executable_path": chromium} if chromium else {}))
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})

        page.goto(f"{base}/", wait_until="domcontentloaded")
        page.locator(".case-queue").wait_for(timeout=20000)
        shot(page, 2400, ".workspace")

        page.locator('[data-preset="safety"]').click()
        page.locator("#free-form button.btn.primary").click()
        page.locator("#pending").get_by_text("Needs human safety review").first.wait_for(
            timeout=20000
        )
        shot(page, 3400, "#pending")

        page.goto(f"{base}/", wait_until="domcontentloaded")
        page.locator(".demo-actions > summary").click()
        page.locator('form[action="/demo/run/A"] button').click()
        approve = page.locator('form[action$="/approve"] button').first
        approve.wait_for(timeout=20000)
        page.locator(".decision-layout").wait_for(timeout=20000)
        shot(page, 3400, "#pending")

        approve.click()
        page.locator(".result-card").get_by_text("COMPLETED").first.wait_for(timeout=20000)
        shot(page, 3400, "#pending")

        page.goto(f"{base}/", wait_until="domcontentloaded")
        page.locator(".demo-actions > summary").click()
        page.locator('form[action="/demo/run/B"] button').click()
        page.locator("#pending").get_by_text("Refund not executed").first.wait_for(
            timeout=20000
        )
        shot(page, 3800, "#pending")

        page.goto(f"{base}/", wait_until="domcontentloaded")
        page.locator(".case-queue").wait_for(timeout=20000)
        shot(page, 3000, ".workspace")
        browser.close()

    from PIL import Image

    images = []
    for path, _ in frames:
        raw = Image.open(path).convert("RGB")
        img = Image.new("RGB", (WIDTH, HEIGHT), (245, 247, 251))
        img.paste(raw.crop((0, 0, WIDTH, min(raw.height, HEIGHT))), (0, 0))
        img = img.resize(
            (OUT_WIDTH, round(img.height * OUT_WIDTH / img.width)), Image.LANCZOS
        )
        images.append(
            img.quantize(
                colors=128,
                method=Image.Quantize.MEDIANCUT,
                dither=Image.Dither.NONE,
            )
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        out,
        save_all=True,
        append_images=images[1:],
        duration=[ms for _, ms in frames],
        loop=0,
        optimize=True,
        disposal=1,
    )
    print(f"{out}: {len(images)} frames, {out.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    argv = sys.argv[1:]
    chromium = None
    if "--chromium" in argv:
        i = argv.index("--chromium")
        chromium = argv[i + 1]
        del argv[i : i + 2]
    if (
        len(argv) != 2
        or not argv[0].startswith(("http://", "https://"))
        or {"-h", "--help"} & set(sys.argv)
    ):
        raise SystemExit(__doc__)
    sys.exit(record(argv[0].rstrip("/"), Path(argv[1]), chromium))
