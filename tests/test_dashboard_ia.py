"""Decision-first dashboard IA: pending decision leads, secondary material folds.

Structural checks only (order, folds, tokens), in the spirit of
test_accessibility: they survive copy edits but catch IA regressions.
"""
from pathlib import Path

from tests.helpers import app_ctx, case_from  # noqa: F401

CSS = (Path(__file__).parent.parent / "app" / "static" / "style.css").read_text()


def test_pending_decision_comes_before_folded_sections(app_ctx):
    client, _, _ = app_ctx
    cid = case_from(client.post("/demo/run/A", follow_redirects=False))
    html = client.get(f"/?case={cid}").text
    # Queue rail, decision summary and money flow lead the page.
    assert 'class="tabs case-queue"' in html
    assert "Decision summary" in html and "Amount at stake" in html
    assert "How the money moves" in html
    assert html.index('id="pending"') < html.index('id="timeline"')
    assert html.index('id="pending"') < html.index('id="failures"')
    # Failure modes, MCP and economics are folded, not deleted.
    assert html.count('<details class="fold"') >= 3
    for heading in ("Failure &amp; safety modes", "Case economics"):
        assert heading in html


def test_topbar_status_is_one_line(app_ctx):
    client, _, _ = app_ctx
    html = client.get("/").text
    assert 'class="status-line"' in html
    assert 'class="badge' not in html


def test_css_uses_oklch_semantic_tokens_and_flat_surfaces():
    assert "--color-accent: oklch(" in CSS
    assert "--color-surface: oklch(" in CSS
    assert "linear-gradient" not in CSS
    assert "backdrop-filter" not in CSS
