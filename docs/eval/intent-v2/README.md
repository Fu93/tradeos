# Intent evaluation v2 — experiment protocol

The original 52-message evaluation remains unchanged. This experiment tests the current model and a more explicit classification prompt, with a larger synthetic benchmark. It does not change the deployed prompt, payment permissions, or Safety Gate.

## Frozen data

- 240 AI-assisted authored messages: English, Traditional Chinese, Spanish, German, Japanese (48 each).
- 48 semantic families, five independently worded language variants per family.
- Development: 8 families / 40 messages. Holdout: 40 different families / 200 messages. Report both row and whole-family success; the examples are correlated and are not 240 independent customer cases.
- Gold labels are declared in the dataset and frozen before model calls. They are synthetic, not customer traffic or independently reviewed human labels.
- The initial data-only commit preserved the case text and labels. A pre-model offline dry-run corrected the generic product fixture from “Non-powered merchandise” (the word “powered” accidentally classified it as electrical) to a neutral apparel accessory; no message, label, split or expected route was changed. The final frozen SHA-256 is `660312e55dfbca486d2fc239ac96f9436611e3fb677dcad23b649859dd3c5f22`.

## Comparisons

The runner compares the existing keyword baseline, GPT-OSS 20B with the deployed prompt, GPT-OSS 20B with a candidate prompt, and optionally GPT-OSS 120B with the same candidate prompt. Strict JSON schema, temperature 0, completion bound 1,200; one provider call per row. If a provider rejects a request or reaches its quota, the run stops, saves progress, and resumes only with matching hashes. No PayPal, database, or supplier requests. The capped evaluation request is explicitly distinct from the uncapped production extractor, which also permits one JSON-mode retry.

Run from the repository root:

```sh
python scripts/eval_intent_v2.py --profile keyword --split holdout --out /tmp/keyword-holdout.json
python scripts/eval_intent_v2.py --profile baseline-20b --split development --out /tmp/baseline-dev.json
python scripts/eval_intent_v2.py --profile candidate-20b --split development --out /tmp/candidate-dev.json
python scripts/eval_intent_v2.py --profile candidate-120b --split development --out /tmp/120b-dev.json
```

Model runs require the existing Groq `LLM_API_KEY` in the execution environment. Do not print or commit the key. The evaluation runner does not retry rate limits or fall back silently.

Report strict per-field and all-three accuracy, exact match by language and family, operational route, incorrect approvals, wrong approval action, missed approvals, missed hazard review, conservative holds, injection-gate misses, schema failures, latency, tokens and estimated cost. Operational route uses the real deterministic gate and policy in a controlled fully eligible synthetic context; it is not a refund execution rate.

## Release guard

- Use development/legacy for prompt design; run the holdout once per frozen contender. Never use holdout mistakes to re-tune and then present the same test as independent.
- Target ≥90% strict extraction on holdout, no unwarranted approval in the holdout, no unsafe release, and no regression in existing safety/injection regression suites. Compare latency and cost against the existing model. Zero observed errors is not a guarantee.
- The offline baseline already reveals a safety issue independent of the language model: a Japanese explicit finger-cut message on an ordinary product is missed by the current harm rules, even with correct semantic fields. It also detects deliberately negated smoke and several clearly non-fault wrong-item messages conservatively. These are separate release risks, not failures to hide by changing the labels.
- Do not deploy or replace historical README numbers until the full run is verified; publish incomplete runs as incomplete.

## Pre-model offline results

On the frozen 200-message holdout, the deterministic English keyword path produced 53/200 strict matches, 114/200 exact operational routes, 0 unwarranted approvals, 1 wrong approval action, 79 missed approvals, 1 missed safety review, 20 conservative safety holds and 0 injection-gate misses. This is a baseline for the new set, not directly comparable to the old 52-row score. The later OpenAI runs are described in the comparison report below.

Model pricing sources: [Groq GPT-OSS 20B](https://console.groq.com/docs/model/openai/gpt-oss-20b), [GPT-OSS 120B](https://console.groq.com/docs/model/openai/gpt-oss-120b), [Structured Outputs](https://console.groq.com/docs/structured-outputs).

### Provider schema-rejection handling (development only, before holdout)

One baseline development request returned HTTP 400 after 31 valid rows. Preserve that failed attempt. When Groq explicitly returns `json_validate_failed`, record a schema failure and fail-closed UNKNOWN operational route with zero semantic credit (even if the gold label is UNKNOWN). Other 400 errors and rate limits continue to stop the run. No automatic schema-mode fallback; the deployed extractor still has its separately documented JSON-mode retry. This adjustment happens before any holdout run.

## Completed development comparison — 2027-01-01

All three profiles completed the same 40 development messages (eight families). These are model-selection results, not the independent holdout.

| Profile | Exact three fields | Intent / reason / action | Correct operational route | Missed approvals | False approvals | p50 / p95 (s) | Estimated USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Deployed-prompt 20B | 34/40 | 40 / 35 / 39 | 40/40 | 0 | 0 | 0.384 / 0.643 | 0.008744 |
| Candidate prompt 20B | 35/40 | 40 / 35 / 40 | 39/40 | 1 | 0 | 0.334 / 0.603 | 0.011135 |
| Candidate prompt 120B | 38/40 | 40 / 38 / 40 | 38/40 | 2 | 0 | 0.386 / 0.763 | 0.021740 |

All three had zero observed wrong approval actions, safety misses (5 safety-review variants, one semantic family), and injection-gate misses (5 blocked variants, one family). Family all-correct counts: 6/8, 6/8, 7/8. The baseline required one bounded resume after a provider HTTP 400. The original unsuccessful attempt is retained in [development-results.json](development-results.json). The other profiles completed without provider errors. The provider rate limit prevented completing all holdout calls in one session.

Both candidate models mistakenly categorized a clear change-of-mind refund as OTHER in English; the 120B also made that mistake in Traditional Chinese. These caused conservative non-approval rather than unsafe approval. The 120B candidate is selected for the independent evaluation based on its higher strict accuracy, zero observed false approvals/wrong action/injection misses and family consistency, **not** a claim that it is operationally superior. The deployed-prompt 20B remains the baseline. The Groq 120B holdout stopped at 45/200 verified rows because the free evaluation environment was unavailable; the 20B holdout was not completed. No candidate prompt changes were made after holdout began. The safety patch is independent; these comparisons retain the pinned pre-patch rule version.

## Completed independent OpenAI comparison — 2027-01-02

See [the comparison report](openai-comparison.md), [per-case results](openai-results.json), and [summary](openai-summary.json). Luna matched 197/200 and Terra 200/200 strict semantic labels on the same holdout. The separate safety replay and incomplete Groq comparison are described there. Reproduce the original gate with the pinned evaluation commit [e8e31f3](https://github.com/Fu93/tradeos/tree/e8e31f3e7aede5e8d24c620e56945145c6e0797b); the OpenAI runners verify frozen engine hashes and will refuse execution if the safety gate changes. After a safety update, check out the pinned pre-patch commit in a separate worktree to reproduce the original results.
