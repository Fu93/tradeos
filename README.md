# TradeOS

TradeOS handles refunds and size exchanges for cross-border merchants. A language model reads the customer message and extracts intent, reason and requested action. Fixed policy rules decide eligibility. The merchant approves each refund by default, and PayPal executes it. Automatic approval is opt-in, capped by amount, and never applies to buyer-agent requests. Buyer agents can request a return through a restricted gateway. No agent tool can approve or refund.

Built solo for the PayPal AI Hackathon 2026. Python, FastAPI, Jinja2.

[Try the PayPal Sandbox demo](https://tradeos-s33z.onrender.com) · [CI](https://github.com/Fu93/tradeos/actions/workflows/ci.yml)

![TradeOS decision-first dashboard: a safety report held for review, an eligible refund awaiting merchant approval, the completed refund, and an expired return rejected](docs/img/demo.gif)

“The shoes are too tight” explains the problem. The customer might want another size or a refund. TradeOS reads the reason and requested action separately. The refundable amount comes from the PayPal capture, not from the customer message. Injury reports route to a person for review.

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

The model reads the message. Policy rules still decide eligibility, so a misread cannot move money.

The eval set holds [52 hand-labelled multilingual messages](docs/eval/dataset.json). Labels follow the schema in `app/intent.py` and were written before the run. The recorded run on 8 November 2026 used `openai/gpt-oss-20b` via Groq, compared against English keyword rules.

| Field | Model | Keywords |
|---|---:|---:|
| Intent | 49/52 (94.2%) | 17/52 (32.7%) |
| Reason | 45/52 (86.5%) | 23/52 (44.2%) |
| Requested action | 48/52 (92.3%) | 17/52 (32.7%) |
| All three fields correct | 41/52 (78.8%) | 17/52 (32.7%) |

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

Open [localhost](http://localhost:8000). Approve Case A to see a completed refund with its evidence timeline. Case B shows the expired return rejected, with no refund call. The default setup uses rule-based safety checks.

## Documentation

- [Case study](docs/ENGINEERING_DECISIONS.md)
- [Safety gate](docs/safety-gate.md)
- [Agent gateway](docs/agent-gateway.md)
- [Technical reference](docs/REFERENCE.md)
