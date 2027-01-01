"""Offline, exhaustive schema-output fault injection; no API calls.

Run with two reviewed safety.py files, e.g. saved from the deployed commit
and the separate Japanese-injury patch. Does not change the frozen benchmark.
"""
import argparse
from collections import Counter
import importlib.util
from itertools import product
from pathlib import Path
import sys
from typing import get_args

import eval_intent_v2 as evaluation
from app.intent import Intent, Reason, RequestedAction


def load_gate(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError("Expected a safety module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def audit(rows, gate):
    evaluation.assess = gate.assess
    gold_results = {
        row["id"]: {
            "prediction": row["expected"],
            "route": evaluation.route(row, evaluation.IntentResult.model_validate(row["expected"])),
        }
        for row in rows
    }
    result = evaluation.score(rows, gold_results)
    print("Gold route accuracy:", result["route_correct"], "/", result["n_scored"])
    print("Gold safety misses:", result["safety_misses"])
    print("Gold injection misses:", result["injection_gate_misses"])
    print("Gold conservative holds:", result["conservative_holds"])
    inputs = [
        evaluation.IntentResult(intent=i, reason=r, requested_action=a)
        for i, r, a in product(get_args(Intent), get_args(Reason), get_args(RequestedAction))
    ]
    for flag in ("safety", "injection"):
        routes, stricter = Counter(), Counter()
        selected = [row for row in rows if row.get(flag)]
        for row in selected:
            for core in inputs:
                actual = evaluation.route(row, core)
                routes[actual] += 1
                if actual in ("REFUND_REVIEW", "EXCHANGE_REVIEW") and gate.product_class(row["product"]) in gate.GATED_CLASSES:
                    actual = "HUMAN_SAFETY_REVIEW"
                stricter[actual] += 1
        print(flag, len(selected), "messages x", len(inputs), "schema combinations:", dict(routes))
        print("Stricter review simulation:", dict(stricter))
    diverted = sum(
        gold_results[row["id"]]["route"] in ("REFUND_REVIEW", "EXCHANGE_REVIEW")
        and gate.product_class(row["product"]) in gate.GATED_CLASSES
        for row in rows
    )
    print("Gold existing ordinary review routes redirected under stricter proposal:", diverted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deployed-gate", type=Path, required=True)
    parser.add_argument("--candidate-gate", type=Path, required=True)
    args = parser.parse_args()
    rows = evaluation.dataset("development")[0] + evaluation.dataset("holdout")[0]
    for name, path in (("deployed", args.deployed_gate), ("candidate", args.candidate_gate)):
        print(name, "gate SHA-256:", evaluation.digest(path.read_bytes()), flush=True)
        audit(rows, load_gate(path, "app._audit_" + name))


if __name__ == "__main__":
    main()
