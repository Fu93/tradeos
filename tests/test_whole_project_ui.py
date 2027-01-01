"""Whole-project UI polish: secondary surfaces share the dashboard system.

Structural checks only: status is dot + text, error and API pages carry the
site shell, slogans stay out of the chrome.
"""
from pathlib import Path

from tests.helpers import app_ctx  # noqa: F401

ROOT = Path(__file__).parent.parent
CSS = (ROOT / "app" / "static" / "style.css").read_text()
BASE = (ROOT / "app" / "templates" / "base.html").read_text()


def test_status_is_dot_and_text_not_pills():
    polish = CSS.split("Whole-project polish", 1)[1]
    assert ".chip::before" in polish
    assert "border-radius: 0" in polish
    assert "--ag-background-color: var(--color-surface)" in polish
    assert "box-shadow: inset" not in polish


def test_chrome_has_no_slogans_but_keeps_demo_label(app_ctx):
    client, _, _ = app_ctx
    html = client.get("/").text
    assert "HACKATHON DEMO" in html and "PayPal MOCK · No real money" in html
    assert "PayPal moves the money" not in html
    assert "Use AI where language is ambiguous" not in BASE


def test_error_and_api_pages_carry_site_shell(app_ctx):
    client, _, _ = app_ctx
    missing = client.get("/no-such-page", headers={"accept": "text/html"})
    assert missing.status_code == 404
    assert 'class="topbar"' in missing.text and 'class="mainnav"' in missing.text
    docs = client.get("/api/docs")
    assert docs.status_code == 200
    assert 'class="topbar"' in docs.text and "/static/style.css" in docs.text


def test_demo_case_caption_does_not_claim_a_real_sandbox_capture_in_mock(app_ctx, monkeypatch):
    client, _, wf = app_ctx
    for mode, expected in [
        ("mock", "Run this case to simulate a PayPal order and capture."),
        ("sandbox", "Run this case to create a test order and capture in PayPal Sandbox."),
        ("unconfigured", "Configure PayPal Sandbox or enable mock mode before running this case."),
        ("live", "PayPal is in live mode; do not run demo cases with real money."),
    ]:
        monkeypatch.setattr(type(wf), "paypal_mode", property(lambda self, current=mode: current))
        html = client.get("/").text
        assert expected in html
        if mode == "mock":
            assert "PayPal MOCK · No real money" in html
            assert "new simulated PayPal order" in html
        elif mode == "sandbox":
            assert "PayPal Sandbox · No real money" in html
            assert "new PayPal Sandbox demo order" in html
        assert "Run this case to create a real PayPal Sandbox order and capture." not in html
