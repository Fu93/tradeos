# TradeOS

TradeOS helps cross-border merchants handle refunds and size exchanges. It puts the customer’s message, order details and policy checks in one inbox so the merchant can review each request before approving it.

[Try the PayPal Sandbox demo](https://tradeos-s33z.onrender.com) · [Read the case study](docs/ENGINEERING_DECISIONS.md) · [Technical reference](docs/REFERENCE.md) · [CI](https://github.com/Fu93/tradeos/actions/workflows/ci.yml)

![TradeOS routes an injury report to safety review and a separate refund request to the merchant](docs/img/demo.gif)

*Scripted walkthrough of a safety hold and a merchant-approved refund using PayPal Sandbox funds.*

## At a glance

“The shoes are too tight” explains the problem. The customer might want another size or a refund. TradeOS reads the reason and requested action separately, looks up the refundable amount on the order and routes injury reports to a person for review.

### Architecture

```mermaid
flowchart TD
    A[Customer or buyer agent] --> B[Extract intent, reason and request]
    B --> C{Safety and policy checks}
    C -->|Risk or missing evidence| D[Hold for a person]
    C -->|Eligible| E{Merchant approval}
    E -->|Approved exchange| F[Arrange replacement]
    E -->|Approved refund| G[PayPal Sandbox Refund API]
    G --> H[Reconcile provider status]
```

### Message extraction

I wrote and labelled [52 multilingual messages](docs/eval/dataset.json) to compare the model with English keyword rules. In [one recorded run](docs/eval/results.json), the model matched all three fields on **41 messages**, compared with **17** for the rules.

| Field | Model | Keywords |
|---|---:|---:|
| Intent | 49/52 (94.2%) | 17/52 |
| Reason | 45/52 | 23/52 |
| Requested action | 48/52 | 17/52 |
| All three fields correct | 41/52 (78.8%) | 17/52 (32.7%) |

<details>
<summary>Policy checks and safety review</summary>

With all other order checks set to pass, the [request eligibility check](docs/eval/results.md) agreed with the labels on 52/52 model outputs and 27/52 keyword outputs. The [workflow tests](tests/test_replay_evidence.py) separately check what happens after approval, expiry or a safety hold.

On a separate [author-labelled safety set](docs/eval/safety_ai_dataset.jsonl), the rules and optional classifier together flagged 82 of 83 risk cases and 10 of 82 ordinary messages. The [100 CPSC incident reports](docs/eval/cpsc_real_text.md) provide a second check on missed escalations.

</details>

### Built during the hackathon

I built TradeOS solo for the PayPal AI Hackathon using AI coding tools. The [implementation history](docs/REFERENCE.md#built-during-the-hackathon) covers the merchant inbox, agent permissions, safety rules and refund checks.

## Run locally

Use a Python 3.12 virtual environment and leave provider keys unset. The following commands replay the recorded examples and start the app with a mock payment client.

```sh
python -m pip install -r requirements-dev.lock
python scripts/replay_evidence.py
python -m pytest -q tests/test_replay_evidence.py
PAYPAL_MOCK=1 python -m uvicorn app.main:app
```

Open [localhost](http://localhost:8000), approve Case A and compare the expired return in Case B. The default setup uses merchant approval and rule-based safety checks. [Automatic approval](docs/REFERENCE.md#autonomy-who-approves-a-case) and the secondary AI safety classifier are opt-in.

### Documentation index

- [Safety gate](docs/safety-gate.md) · [Partial refunds](docs/partial-refunds.md) · [Read-only disputes](docs/disputes-readonly.md)
- [Sandbox verification](docs/sandbox-verification.md) · [Impact evidence](docs/impact-proof.md) · [Demo script](docs/demo-video-script.md)
- [Configuration](docs/REFERENCE.md#environment-variables) · [Submission record and deployment](docs/REFERENCE.md) · [MIT licence](LICENSE)
