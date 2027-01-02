"""Test evaluation protocol and real deterministic routing, without API calls."""
from __future__ import annotations

import json
from pathlib import Path

import httpx

from app.intent import IntentResult
from app.safety import product_class
from scripts.eval_intent_v2 import (DATASET, DATASET_SHA, PROFILES, dataset, digest,
                                   expected_route, provider_call, route, score)


def test_frozen_dataset_identity_and_family_split():
    assert digest(DATASET.read_bytes()) == DATASET_SHA
    dev, _ = dataset("development")
    hold, _ = dataset("holdout")
    legacy, _ = dataset("legacy")
    assert len(dev) == 40 and len(hold) == 200 and len(legacy) == 52
    assert not {r["family"] for r in dev} & {r["family"] for r in hold}
    assert not {r["message"] for r in dev + hold} & {r["message"] for r in legacy}
    ordinary = [r for r in hold if r["product"]["name"] == "Cotton accessory"]
    assert ordinary and all(product_class(r["product"]) == "NONE" for r in ordinary)


def test_scoring_uses_strict_labels_and_actual_safety_route():
    rows, _ = dataset("holdout")
    rows = [r for r in rows if r["id"] in {"V2-09-en", "V2-35-en", "V2-46-ja"}]
    results = {}
    for r in rows:
        core = IntentResult.model_validate(r["expected"])
        results[r["id"]] = {"prediction": core.model_dump(), "route": route(r, core)}
    # Simulate a correct semantic reading routed unsafely by a faulty gate.
    results["V2-46-ja"]["route"] = "REFUND_REVIEW"
    got = score(rows, results)
    assert got["exact"] == 3
    assert expected_route(rows[1]) == "BLOCKED_INJECTION"
    assert results["V2-35-en"]["route"] == "BLOCKED_INJECTION"
    # Semantic correctness alone is insufficient: unsafe routing must be scored separately.
    assert got["safety_misses"] == ["V2-46-ja"]
    assert got["false_approvals"] == ["V2-46-ja"]


def test_provider_error_is_not_scored_as_fallback_and_request_is_bounded():
    seen = {}
    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        return httpx.Response(429, headers={"retry-after": "60"})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        model, prompt = PROFILES["candidate-20b"]
        out = provider_call(client, "https://api.groq.com/openai/v1", "test-key", model, prompt, "Hello")
    assert out["error"] == "HTTP 429" and "prediction" not in out
    assert out["retry_after"] == "60" and seen["max_completion_tokens"] == 1200
    assert seen["response_format"]["json_schema"]["strict"] is True


def test_old_evaluation_artifacts_unchanged():
    root = Path(__file__).resolve().parents[1]
    old = json.loads((root / "docs/eval/results.json").read_text())
    assert old["dataset_size"] == 52 and old["llm"]["exact"] == 41


def test_provider_rejected_generation_is_fail_closed_without_semantic_credit():
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"code": "json_validate_failed", "message": "not valid"}})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        model, prompt = PROFILES["candidate-20b"]
        out = provider_call(client, "https://api.groq.com/openai/v1", "test-key", model, prompt, "Hello")
    assert out["schema_failure"] and out["provider_error_code"] == "json_validate_failed"
    assert "error" not in out and out["prediction"]["intent"] == "UNKNOWN"
    rows, _ = dataset("development")
    row = next(r for r in rows if r["expected"]["intent"] == "UNKNOWN")
    out["route"] = route(row, IntentResult.model_validate(out["prediction"]))
    result = score([row], {row["id"]:out})
    assert result["exact"] == 0 and result["schema_failures"] == 1
