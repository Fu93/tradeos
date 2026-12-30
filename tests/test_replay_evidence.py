"""Separate evidence for saved predictions, policy gates and mock financial outcomes."""
from copy import deepcopy

import pytest

from app.safety import SAFETY_STATUS
from scripts.replay_evidence import DATASET, EVAL, OUT_JSON, audit, compare_runs, read, safety_counts


def test_published_denominators_and_separate_cohorts():
    evidence = audit([OUT_JSON])
    intent = evidence["extraction"]
    assert "changed_messages" not in intent
    saved, = intent["runs"]
    assert [saved[key] for key in ("n", "intent", "reason", "requested_action", "exact")] == [52, 49, 45, 48, 41]
    assert saved["policy_decision_match"] == 52
    assert intent["current_keywords"]["exact"] == 17
    assert intent["current_keywords"]["policy_decision_match"] == 27
    labelled = evidence["safety_ai"]
    assert (labelled["positives"], labelled["negatives"]) == (83, 82)
    assert labelled["saved_union"] == {"missed": 1, "false_alarms": 10}
    assert labelled["saved_model"] == {"missed": 2, "false_alarms": 0}
    assert labelled["current_rules"] == {"missed": 46, "false_alarms": 10}
    incidents = evidence["cpsc_real_text"]
    assert (incidents["positives"], incidents["negatives"]) == (100, 0)
    assert all(incidents[key]["false_alarms"] is None for key in ("saved_rules", "saved_union", "current_rules"))
    assert incidents["current_rules"]["missed"] == 33


def test_runs_must_match_and_variation_is_counted_per_message():
    messages, first = read(DATASET)["messages"], read(OUT_JSON)
    other = deepcopy(first)
    with pytest.raises(ValueError, match="distinct"):
        compare_runs(messages, [first, other])
    other["run_at"] = "fixture-only-second-run"
    other["rows"][0]["llm"]["reason"] = "UNKNOWN"
    compared = compare_runs(messages, [first, other])
    assert compared["changed_messages"] == {"intent": 0, "reason": 1, "requested_action": 0}
    other["rows"][0]["llm_unavailable"] = True
    with pytest.raises(ValueError, match="Fallback"):
        compare_runs(messages, [other])
    other["rows"].reverse()
    with pytest.raises(ValueError, match="ordered"):
        compare_runs(messages, [other])


def test_safety_labels_must_align():
    import json
    sample = [json.loads(s) for s in (EVAL / "safety_ai_dataset.jsonl").read_text(encoding="utf-8").splitlines()]
    rows = read(EVAL / "safety_ai_results.json")["rows"]
    rows[0]["label"] = 0
    with pytest.raises(ValueError, match="Unaligned"):
        safety_counts(sample, rows, cpsc=False)


# New synthetic scenarios, separate from the 52 saved predictions. The same
# request can produce different decisions when the order is outside the window.
REFUND = "The left trainer was too tight on arrival. Please refund this pair."
SWAP = "These are too small. Could you exchange this pair for size 46?"
HARM = "The lining burned my ankle. I want a refund for the damaged shoes."


@pytest.mark.parametrize(("message", "late", "decision", "after", "refunds"), [
    (REFUND, False, "ELIGIBLE", "REFUND_COMPLETED", 1),
    (REFUND, True, "REJECTED", "REJECTED", 0),
    (SWAP, False, "EXCHANGE_ELIGIBLE", "EXCHANGE_ARRANGED", 0),
    (SWAP, True, "REJECTED", "REJECTED", 0),
    (HARM, False, SAFETY_STATUS, SAFETY_STATUS, 0),
    (HARM, True, SAFETY_STATUS, SAFETY_STATUS, 0),
    ("Can you send a tracking link for the blue pair?", False, "REJECTED", "REJECTED", 0),
    ("Please refund the pair from order seven.", False, "REJECTED", "REJECTED", 0),
])
def test_default_workflow_actions(workflow, paypal, message, late, decision, after, refunds):
    case_id = workflow.run_free_text(message, late=late)
    before = workflow.db.get_case(case_id)
    assert before["decision"] == decision
    paypal.refund_capture.assert_not_called()
    if decision in {"ELIGIBLE", "EXCHANGE_ELIGIBLE"}:
        assert before["status"] == "PENDING_APPROVAL"
        workflow.approve(case_id)
    assert workflow.db.get_case(case_id)["status"] == after
    assert paypal.refund_capture.call_count == refunds
