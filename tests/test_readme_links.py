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
    for h in ("## Architecture", "## Message extraction", "## Run locally", "## Documentation"):
        assert h in README, h
    assert "```mermaid" in README and "Refund API" in README.split("```mermaid")[1].split("```")[0]


def test_documentation_index_lists_core_docs():
    idx = README.split("## Documentation")[1]
    for name in ("ENGINEERING_DECISIONS.md", "safety-gate.md", "agent-gateway.md", "REFERENCE.md"):
        assert f"docs/{name}" in idx, name


def test_scope_does_not_contradict_partial_refunds():
    assert "autonomous financial decisions, partial refunds" not in README
    assert "PAYPAL_MOCK=1" in README and "PayPal Sandbox" in README
