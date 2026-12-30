"""README hygiene: every relative link resolves, the overview sections exist, no stale 'partial refunds out of scope'."""
import re

import pytest
from pathlib import Path

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text()


@pytest.mark.parametrize("path", [ROOT / "README.md", ROOT / "docs" / "REFERENCE.md", ROOT / "docs" / "ENGINEERING_DECISIONS.md"])
def test_relative_links_resolve(path):
    targets = set(re.findall(r"\]\((?!https?:|#|mailto:)([^)\s]+)\)", path.read_text(encoding="utf-8")))
    assert targets
    missing = [t for t in targets if not (path.parent / t.split("#")[0]).exists()]
    assert not missing, missing


def test_overview_sections_present():
    for h in ("## At a glance", "### Architecture", "### Message extraction", "### Built during the hackathon",
              "### Documentation index"):
        assert h in README, h
    assert "```mermaid" in README and "Refund API" in README.split("```mermaid")[1].split("```")[0]


def test_every_doc_is_indexed():
    idx = README.split("### Documentation index")[1].split("\n## ")[0]
    for name in ("safety-gate.md", "partial-refunds.md", "disputes-readonly.md", "sandbox-verification.md",
                 "impact-proof.md", "demo-video-script.md"):
        assert f"docs/{name}" in idx, name


def test_scope_does_not_contradict_partial_refunds():
    assert "autonomous financial decisions, partial refunds" not in README
    assert "PAYPAL_MOCK=1" in README and "PayPal Sandbox" in README
