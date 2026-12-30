# TradeOS

A returns desk for small cross-border merchants. Customers and buying agents can request a refund or size exchange. In the default workflow, the merchant decides whether to approve it.

[Try the PayPal Sandbox demo](https://tradeos-s33z.onrender.com) · [Read the case study](docs/ENGINEERING_DECISIONS.md) · [Technical reference](docs/REFERENCE.md) · [CI](https://github.com/Fu93/tradeos/actions/workflows/ci.yml)

![Recorded Sandbox walkthrough showing a safety hold and a merchant approval](docs/img/demo.gif)

*Scripted browser walkthrough recorded on 25 October 2026. The script plays both the requesting agent and the approving merchant. The PayPal calls use Sandbox funds.*

## At a glance

A message such as “The shoes are too tight” could lead to a refund, an exchange or a follow-up question. The order record supplies the amount. If the customer reports an injury, a person reviews the case before a supplier task or refund can start.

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

### What is proven, and how strongly

On **52 author-labelled multilingual messages**, one recorded model run produced these results. The baseline uses English keyword rules.

| Measure | Model | Keywords |
|---|---:|---:|
| Intent | 49/52 (94.2%) | 17/52 |
| Reason | 45/52 | 23/52 |
| Requested action | 48/52 | 17/52 |
| All three fields correct | 41/52 (78.8%) | 17/52 (32.7%) |
| Same request eligibility as the label, all other checks passing | 52/52 | 27/52 |

**94.2% measures intent alone.** The [saved predictions](docs/eval/results.json) contain no independent blind test of final actions. On a separate [authored safety set](docs/eval/safety_ai_dataset.jsonl), the combined gate missed 1/83 risk cases and flagged 10/82 ordinary messages. The [100 CPSC reports](docs/eval/cpsc_real_text.md) test missed escalations only.

### Built during the hackathon

Hao En Fu built this solo PayPal AI Hackathon project with AI coding assistance. The [implementation history](docs/REFERENCE.md#built-during-the-hackathon) covers the merchant inbox, safety rules, agent permissions and refund checks. [Engineering decisions](docs/ENGINEERING_DECISIONS.md) links each trade-off to code and tests.

## Run locally

From the repository root in a Python 3.12 virtual environment, run the offline checks before starting the mock server.

```sh
python -m pip install -r requirements-dev.lock
python scripts/replay_evidence.py
python -m pytest -q tests/test_replay_evidence.py
PAYPAL_MOCK=1 python -m uvicorn app.main:app
```

Open [localhost](http://localhost:8000), approve Case A and compare the expired return in Case B. Leave provider keys unset for this exercise.

### Documentation index

- [Safety gate](docs/safety-gate.md) · [Partial refunds](docs/partial-refunds.md) · [Read-only disputes](docs/disputes-readonly.md)
- [Sandbox verification](docs/sandbox-verification.md) · [Impact evidence](docs/impact-proof.md) · [Demo script](docs/demo-video-script.md)
- [Configuration](docs/REFERENCE.md#environment-variables) · [Submission record and deployment](docs/REFERENCE.md) · [MIT licence](LICENSE)

## Scope

The local mock checks software behaviour. Sandbox exercises provider APIs with test funds. Neither measures live settlement, customer outcomes or merchant time saved. The optional [policy-based automatic approval mode](docs/REFERENCE.md#autonomy-who-approves-a-case) and secondary AI safety classifier are off by default.
