"""Read-only audit of saved predictions. Zero network calls, database writes or payments."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.intent import IntentResult, KeywordIntentExtractor
from app.safety import assess
from scripts.eval_intent import DATASET, FIELDS, OUT_JSON, same_dataset, score

EVAL = DATASET.parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_run(messages, run):
    rows = run["rows"]
    if not messages or not same_dataset(messages, rows) or not run.get("model"):
        raise ValueError("A complete model run on the same ordered messages and labels is required")
    for row in rows:
        if row.get("llm_unavailable") is not False or not row.get("llm_extractor", "").startswith("llm:"):
            raise ValueError("Fallback or missing model result")
        IntentResult.model_validate(row["llm"])
    return rows


def compare_runs(messages, runs):
    """A timestamp is a duplicate guard, not proof of independent collection."""
    if len({r["run_at"] for r in runs}) != len(runs) or len({r["model"] for r in runs}) != 1:
        raise ValueError("Provide distinct runs of one model")
    predictions = [check_run(messages, run) for run in runs]
    report = {"model": runs[0]["model"], "n": len(messages), "runs": []}
    for run, rows in zip(runs, predictions, strict=True):
        report["runs"].append({"run_at": run["run_at"], **score(rows, "llm")})
    if len(runs) > 1:
        report["changed_messages"] = {
            key: sum(len({row["llm"][key] for row in group}) > 1 for group in zip(*predictions, strict=True))
            for key in FIELDS
        }
    fresh = KeywordIntentExtractor()
    baseline = [dict(msg, keyword=fresh.extract(msg["message"]).result.model_dump()) for msg in messages]
    report["current_keywords"] = score(baseline, "keyword")
    return report


def safety_counts(sample, saved, *, cpsc):
    if not sample or len(sample) != len(saved) or len({s["id"] for s in sample}) != len(sample):
        raise ValueError("Incomplete or duplicate safety sample")
    counts = {"positives": 0, "negatives": 0}
    layers = ("saved_rules", "saved_model", "saved_union", "current_rules")
    for layer in layers:
        counts[layer] = {"missed": 0, "false_alarms": 0}
    for item, row in zip(sample, saved, strict=True):
        fields = ("id", "report_no") if cpsc else ("product", "category", "language", "message")
        label = item["label_escalate"]
        if (any(item[k] != row[k] for k in fields) or label not in (0, 1) or label != row["label"]
                or row["ai_ok"] is not True or any(type(row[k]) is not bool for k in ("keyword", "ai", "combined"))
                or row["combined"] != (row["keyword"] or row["ai"])):
            raise ValueError("Unaligned safety data or incomplete classification")
        product = {"name": item["product"], "category": item["product_category"], "sku": item.get("report_no", "")}
        current = assess(item["message"], product).flagged
        counts["positives" if label else "negatives"] += 1
        for layer, flag in zip(layers, (row["keyword"], row["ai"], row["combined"], current), strict=True):
            if flag != bool(label):
                counts[layer]["missed" if label else "false_alarms"] += 1
    for layer in layers:
        for key, denom in (("missed", "positives"), ("false_alarms", "negatives")):
            if not counts[denom]:
                counts[layer][key] = None
    return counts


def audit(paths):
    messages = read(DATASET)["messages"]
    if len({m["id"] for m in messages}) != len(messages) or len({m["message"] for m in messages}) != len(messages):
        raise ValueError("Duplicate intent item")
    report = {"extraction": compare_runs(messages, [read(path) for path in paths])}
    for name, source in (("safety_ai", "safety_ai_dataset"), ("cpsc_real_text", "cpsc_real_text_sample")):
        sample = [json.loads(line) for line in (EVAL / f"{source}.jsonl").read_text(encoding="utf-8").splitlines()]
        report[name] = safety_counts(sample, read(EVAL / f"{name}_results.json")["rows"], cpsc=name == "cpsc_real_text")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="*", help="Saved eval_intent.py results.json files")
    args = parser.parse_args()
    print(json.dumps(audit(args.runs or [OUT_JSON]), indent=2))
