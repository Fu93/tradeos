# TradeOS

TradeOS is a returns workspace for cross-border merchants. It brings multilingual customer messages and buyer-agent requests into one inbox, shows the policy decision and refundable amount, and gives the merchant a clear next step. Eligible refunds run through PayPal Sandbox after approval; the exchange path uses a simulated supplier.

Buyer-agent requests require merchant approval. Ordinary customer refunds support optional, amount-capped automatic approval under the merchant's policy.

Built solo for the PayPal AI Hackathon 2026. Python, FastAPI, Jinja2.

[Try the PayPal Sandbox demo](https://tradeos-s33z.onrender.com) · [CI](https://github.com/Fu93/tradeos/actions/workflows/ci.yml)

Recorded on the hosted PayPal Sandbox demo: human safety review, merchant approval, a completed test refund with verified webhook, and an expired return.

![TradeOS PayPal Sandbox walkthrough](docs/img/demo.gif)

“The shoes are too tight” could be a refund request or a size exchange. TradeOS extracts the reason and requested action separately, verifies the refundable amount against the PayPal capture, and routes possible product hazards to human review.

## Architecture

```mermaid
flowchart TD
    A[Customer or buyer agent] --> B[Extract intent, reason and request]
    B --> C{Safety and policy checks}
    C -->|Risk or missing evidence| D[Hold for a person]
    C -->|Eligible| E{Merchant approval}
    E -->|Approved exchange| F[Arrange replacement]
    E -->|Approved refund| G[PayPal Refund API]
    G --> H[Reconcile provider status]
```

## Message extraction

Structured intent informs the policy engine. Payment facts, eligibility checks and the configured approval policy govern refund execution.

The [expanded evaluation](docs/eval/intent-v2/README.md) uses 240 synthetic messages across English, Traditional Chinese, Spanish, German and Japanese, with a frozen 200-message holdout of 40 semantic families. Three-field exact match requires intent, reason and requested action all to be correct.

| Holdout comparator | All three fields correct | Correct policy/safety route |
|---|---:|---:|
| Keyword rules | 53/200 (26.5%) | 114/200 (57.0%) |
| GPT-6 Luna | 197/200 (98.5%) | 189/200 (94.5%) |
| GPT-6.1 Terra | 200/200 (100%) | 190/200 (95.0%) |

Luna and Terra used the same candidate prompt and frozen policy and safety rules. The [comparison report](docs/eval/intent-v2/openai-comparison.md) includes per-case output, latency, cost and an independent safety-patch replay. The hosted Sandbox uses GPT-OSS 20B via Groq; the expanded OpenAI results are experimental, separate from the deployed model.

<details>
<summary>Original 52-message model benchmark</summary>

The [evaluation set](docs/eval/dataset.json) contains 52 authored, hand-labelled multilingual messages. The labels were frozen before the 8 November 2026 run, which compared `openai/gpt-oss-20b` via Groq with English keyword rules.

| Field | Model | Keywords |
|---|---:|---:|
| Intent | 49/52 (94.2%) | 17/52 (32.7%) |
| Reason | 45/52 (86.5%) | 23/52 (44.2%) |
| Requested action | 48/52 (92.3%) | 17/52 (32.7%) |
| All three fields correct | 41/52 (78.8%) | 17/52 (32.7%) |

</details>

<details>
<summary>Policy checks and safety review</summary>

- On a separate [labelled safety set](docs/eval/safety_ai_dataset.jsonl), the rules and optional classifier flagged 82 of 83 risk cases for review.
- On 100 incident reports from the U.S. Consumer Product Safety Commission (CPSC), the keyword and AI layers together missed 3 of 100 hazard reports. Details: [CPSC check](docs/eval/cpsc_real_text.md).

</details>

## Run locally

Use a Python 3.12 virtual environment and leave provider keys unset. The following commands replay the recorded examples and start the app with a mock payment client.

```sh
python -m pip install -r requirements-dev.lock
python scripts/replay_evidence.py
python -m pytest -q tests/test_replay_evidence.py
PAYPAL_MOCK=1 python -m uvicorn app.main:app
```

Open [localhost](http://localhost:8000). Run and approve Case A to follow an eligible refund through the audit trail. Case B demonstrates an expired return. The local setup uses a mock payment client and rule-based safety checks.

## Documentation

- [Case study](docs/ENGINEERING_DECISIONS.md)
- [Safety gate](docs/safety-gate.md)
- [Agent gateway](docs/agent-gateway.md)
- [Technical reference](docs/REFERENCE.md)
