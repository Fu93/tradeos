"""Separate OpenAI comparator for frozen TradeOS v2 benchmark. No production changes.
Requires OPENAI_API_KEY for user's Personal project. Do not use Groq key.
No API calls in --dry-run. Use fresh output file per split. All test text synthetic.
"""

from __future__ import annotations
import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
import httpx
import eval_intent_v2 as frozen

MODEL = "gpt-6.1-terra"
BASE = "https://api.openai.com/v1/chat/completions"
PRICE = (1.00, 5.00)
MAX_TOKENS = frozen.MAX_COMPLETION_TOKENS
FROZEN_HASH = "365431b581b2779287d8dfe5e5f2ab4838d6d454cce42408de71897b137cba00"
ENGINE = {
    "intent": "1fb8cab52f7502dbc4049a0eefb8bae64233a974914f47f51ee590b9a1038ed6",
    "policy": "5a8328ba1076371fdcd4963090034cc55682d04926785fc6881dd356cde84c5a",
    "safety": "241c6e9410b55b161302faba2921b0eca0e31aa624783fdf7a7c0f8b53eb6e9d",
}


def verify():
    if frozen.digest(Path(frozen.__file__).read_bytes()) != FROZEN_HASH:
        raise ValueError("Frozen runner mismatch")
    for n, h in ENGINE.items():
        if frozen.digest((frozen.ROOT / f"app/{n}.py").read_bytes()) != h:
            raise ValueError(f"Frozen engine mismatch: {n}")


def payload(text):
    return {
        "model": MODEL,
        "reasoning_effort": "none",
        "temperature": 0,
        "max_completion_tokens": MAX_TOKENS,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "customer_intent", "strict": True, "schema": frozen.SCHEMA},
        },
        "messages": [{"role": "system", "content": frozen.CANDIDATE_PROMPT}, {"role": "user", "content": text}],
        "store": False,
    }


def parse(response, elapsed):
    rates = {k: v for k, v in response.headers.items() if k.startswith("x-ratelimit-")}
    if response.status_code != 200:
        try:
            code = response.json().get("error", {}).get("code")
        except (AttributeError, ValueError):
            code = None
        return {
            "error": f"HTTP {response.status_code}",
            "provider_error_code": code
            if code
            in {
                "rate_limit_exceeded",
                "invalid_request_error",
                "model_not_found",
                "credit_balance_exhausted",
                "json_validate_failed",
                "insufficient_quota",
                "api_key_spend_limit_exceeded",
            }
            else None,
            "latency_s": elapsed,
            "retry_after": response.headers.get("retry-after"),
            "rate_limits": rates,
        }
    data = response.json()
    ch = data["choices"][0]
    message = ch.get("message", {})
    core, _ = frozen.parse_llm_output(message.get("content") or "")
    bad = core is None or bool(message.get("refusal")) or ch.get("finish_reason") != "stop"
    return {
        "prediction": {"intent": "UNKNOWN", "reason": "UNKNOWN", "requested_action": "UNKNOWN"}
        if bad
        else core.model_dump(),
        "schema_failure": bad,
        "finish_reason": ch.get("finish_reason"),
        "latency_s": elapsed,
        "usage": data.get("usage") or {},
        "rate_limits": rates,
    }


def cost(metrics):
    tok = metrics["tokens"]
    return round((tok.get("prompt_tokens", 0) * PRICE[0] + tok.get("completion_tokens", 0) * PRICE[1]) / 1_000_000, 6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["development", "holdout"], required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-requests", type=int, default=240)
    ap.add_argument("--budget-usd", type=float, default=1.0)
    args = ap.parse_args()
    verify()
    rows, h = frozen.dataset(args.split)
    identity = {
        "profile": "openai-terra-candidate",
        "split": args.split,
        "dataset_sha256": h,
        "model": MODEL,
        "prompt_sha256": frozen.digest(frozen.CANDIDATE_PROMPT.encode()),
        "schema_sha256": frozen.digest(frozen.canonical(frozen.SCHEMA).encode()),
        "engine_sha256": ENGINE,
        "frozen_runner_sha256": FROZEN_HASH,
        "reasoning_effort": "none",
        "temperature": 0,
        "max_completion_tokens": MAX_TOKENS,
        "store": False,
        "provider": "OpenAI",
        "endpoint": BASE,
    }
    if args.dry_run:
        res = {}
        for row in rows:
            validate = frozen.IntentResult.model_validate(row["expected"])
            res[row["id"]] = {
                "prediction": validate.model_dump(),
                "route": frozen.route(row, validate),
                "schema_failure": False,
                "usage": {},
            }
            assert payload(row["message"])["messages"][1]["content"] == row["message"]
        print(
            json.dumps(
                {
                    "synthetic_gold_replay": frozen.score(rows, res),
                    "identity": identity,
                    "n": len(rows),
                    "not_model_results": True,
                },
                ensure_ascii=False,
            )
        )
        return
    if not args.out or not 1 <= args.max_requests <= 240 or not 0 < args.budget_usd <= 2:
        ap.error("Need out file, bounded requests 1–240 and budget <= US$2")
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        ap.error("OPENAI_API_KEY not configured; no API calls made")
    data = (
        json.loads(args.out.read_text())
        if args.out.exists()
        else {"identity": identity, "started_at": datetime.now(timezone.utc).isoformat(), "results": {}, "attempts": []}
    )
    if data["identity"] != identity:
        ap.error("Output identity differs. Use fresh file.")
    res = data["results"]
    data.pop("stop_reason", None)
    count = 0
    with httpx.Client(timeout=40.0, follow_redirects=False) as client:
        for row in rows:
            if row["id"] in res:
                continue
            if count >= args.max_requests:
                break
            # Conservative upper bound based on payload UTF-8 bytes as input token bound, plus maximum output.
            bound = (
                len(json.dumps(payload(row["message"]), ensure_ascii=False).encode()) * PRICE[0] + MAX_TOKENS * PRICE[1]
            ) / 1_000_000
            if cost(frozen.score(rows, res)) + bound > args.budget_usd:
                data["stop_reason"] = "Estimated budget reserve reached"
                break
            t0 = time.monotonic()
            count += 1
            try:
                r = client.post(BASE, headers={"Authorization": f"Bearer {key}"}, json=payload(row["message"]))
                out = parse(r, round(time.monotonic() - t0, 4))
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                out = {"error": type(exc).__name__}
            if "error" in out:
                data["attempts"].append({"id": row["id"], **out})
                data["stop_reason"] = out["error"]
                break
            out["route"] = frozen.route(row, frozen.IntentResult.model_validate(out["prediction"]))
            res[row["id"]] = out
            data["metrics"] = frozen.score(rows, res)
            data["estimated_usd"] = cost(data["metrics"])
            frozen.write(args.out, data)
            if len(res) % 10 == 0:
                print(f"{args.split} {len(res)}/{len(rows)}", flush=True)
            time.sleep(max(0, 0.7 - (time.monotonic() - t0)))
    data["metrics"] = frozen.score(rows, res)
    data["estimated_usd"] = cost(data["metrics"])
    data["completed"] = len(res) == len(rows)
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    frozen.write(args.out, data)
    print(
        json.dumps({k: data[k] for k in ["identity", "metrics", "estimated_usd", "completed"]}, ensure_ascii=False),
        flush=True,
    )


if __name__ == "__main__":
    main()
