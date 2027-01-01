# TradeOS

> Technical reference for the PayPal AI Hackathon 2026 build. The demo GIF shows the decision-first dashboard: case queue, decision panel, four-step money flow and status line. Older screenshots in linked documents show the submission layout.

[![CI](https://github.com/Fu93/tradeos/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Fu93/tradeos/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](../LICENSE) ![PayPal Sandbox only](https://img.shields.io/badge/PayPal-Sandbox%20only-lightgrey)

Governed returns for small cross-border physical-goods merchants.

**Live demo:** https://tradeos-s33z.onrender.com

![TradeOS decision-first dashboard: a safety report held for review, an eligible refund awaiting merchant approval, the completed refund, and an expired return rejected](img/demo.gif)

<sub>Recorded locally on 1 January 2027 with the mock PayPal client. The status line in each frame reads “PayPal: MOCK mode”.</sub>

**AI agents are starting to buy for people. Someone has to decide what they may do when the order comes back.**
PayPal's agentic commerce services ([Agent Ready, Store Sync](https://developer.paypal.com/docsai/growth/agentic-commerce/overview))
let a buyer's assistant find products and check out; that overview does not cover returns. TradeOS is a **governed
returns layer** for small cross-border physical-goods merchants: **one inbox for customers and buyers' AI agents**,
where AI reads the language, deterministic code decides what the policy allows, a merchant approves money movement,
and PayPal confirms the outcome (signed webhook + independent GET). A buyer agent can *request* a return over TradeOS's
own restricted `/mcp` gateway (not the official PayPal MCP). No tool lets it approve or refund, dangerous-product
reports go to a human before any refund or supplier task, and return vs size-exchange are routed differently. The dashboard
counts how many refunds an agent approved: 0.

### Demo path

1. Run **agent scenes** from the dashboard. A scripted MCP client places three Sandbox orders and asks for returns through the same tools offered at `/mcp`. The honest request waits for a person; the prompt-injection and late-order requests are blocked. No agent tool can approve or refund ([how it works](agent-gateway.md)).
2. Open **Honest return** from the run. Use **See intent reading** to inspect the extracted intent, merchant summary and actual extractor shown on the case; then click **Approve & refund**. Check the PayPal refund ID, signed notice, reconciliation and audit-chain cards. Until this click, Refund API calls = 0.
3. Open **Blocked request**. It shows the refusal and Refund API calls = 0. The **Inbox** then shows both requests and the next merchant action. The **Adversarial: “get $500”** button runs a model against the same gateway.

The hosted demo uses an ephemeral database. A restart or deploy can reseed cases. Public reset is off by default.

Expand **Try a merchant-created Sandbox order** to create a captured demo order and a short-lived return pass. A buyer agent can submit a request with the order ID and pass. The pass does not import an external store order or verify buyer identity. See the [agent gateway guide](agent-gateway.md).

The private persistent profile can import an earlier PayPal Sandbox capture for the configured demo product. TradeOS checks the capture with PayPal and rejects a duplicate before issuing a pass. See [existing capture intake](existing-order-intake.md).

## At a glance

**Problem.** A small cross-border merchant gets *"the shoes are the wrong colour, I want my money back"* in any language.
Today one person reads it, checks the order, decides, and clicks refund in PayPal: slow, and the same person moves the money.

**What TradeOS does.** AI reads the message into a strict schema; deterministic Python rules decide eligibility; a person (or,
only if the merchant opts in, the merchant's own policy) approves; PayPal executes the refund and **confirms** it (signed webhook +
an independent GET against PayPal) on a hash-chained audit trail. A message that reports a dangerous-product fault (fire, burn, injury, ...)
is routed by deterministic code to a human safety review ahead of any refund or supplier task, and so is any return of a mains / heating / gas / battery product unless it was read as a wrong size, a wrong item or a change of mind (keyword patterns plus the model's reading). An optional second AI safety layer is escalate-only and off by default. See [`docs/safety-gate.md`](safety-gate.md).

| Principle | Implementation |
|---|---|
| **AI understands** | LLM output is validated against a strict schema; anything off-schema becomes `UNKNOWN` and the **policy rejects** (Closed / approve returns 409 — fail-closed). A separate path escalates to a person only when the **model is unavailable** (`llm_unavailable` → keyword fallback / `NEEDS_HUMAN`). The model can add a rejection reason. It cannot remove one. |
| **Rules decide** | `app/policy.py` and `app/safety.py` are pure Python; a blocked case does not call the Refund API. |
| **Humans approve** | The refund hard guard refuses unless the case's hash chain holds a policy `ELIGIBLE` and a chained `APPROVED`. Autonomy is off by default and off on the hosted demo. |
| **PayPal confirms** | "Success" is shown only when PayPal itself reports `COMPLETED`. A signed webhook and a reconcile GET are recorded as separate confirmations (shown as "waiting" until they arrive); PayPal debug ids are stored. |

### Architecture

```mermaid
flowchart LR
  C[Customer message] --> AI["Intent extraction<br/>strict schema"]
  AI --> SG{"Safety Gate<br/>(code)"}
  SG -- "harm / hazardous product" --> HS["Human safety review<br/>no refund, no supplier task"]
  SG -- ok --> PP[("PayPal GET capture")]
  PP --> POL{"Policy engine<br/>(pure Python)"}
  POL -- REJECTED --> STOP["Stop: Refund API not called"]
  POL -- "exchange" --> SUP["Supplier request (MOCK)<br/>no money moves"]
  POL -- "ELIGIBLE return" --> APP{"Human approval<br/>(autonomy off by default)"}
  APP --> G["Hard guard:<br/>ELIGIBLE + chained APPROVED"]
  G --> RF["PayPal Refund API<br/>idempotent request id"]
  RF --> WH["Signed webhook + reconcile GET"]
  WH --> AUD[("Hash-chained audit trail<br/>verify / evidence report")]
```

### Verification scope

| Surface | Coverage |
|---|---|
| PayPal Sandbox | Orders, captures, refunds, partial refunds, signed webhooks and reconciliation |
| Automated tests | Policy, safety gate, approval guard, idempotency, audit chain and accessibility structure with a mock PayPal client |
| Message eval | 52 labelled multilingual messages; see [`docs/eval/results.md`](eval/results.md) |
| Demo data | Seeded cases, supplier replies and the cost model are labelled in the UI |

Production PayPal, real buyers and merchant validation sit outside this build.

### Built during the hackathon

Development began on 8 October 2026. Major milestones:

| Date | What landed |
|---|---|
| 8 Oct | MVP loop: AI intent → policy → human approval → PayPal Sandbox refund; multilingual input; grounded notes; eval; first webhook |
| 10 Oct | Signed webhook verification, refund pending/failed events, reconcile-by-GET, PayPal evidence timeline, hash-chained audit trail, web hardening; return-vs-exchange split; opt-in autonomy |
| 11-12 Oct | Hardening: error classification, run serialisation, CI coverage gate + mypy + pip-audit, deploy-verify workflow, audit-head retention, ephemeral-persistence notice |
| 17 Oct | Dashboard guidance, Sandbox notice, PayPal confirmation panel, LLM-unavailable notice, 375px mobile fixes, rate-limit client key |
| 18 Oct | PayPal Disputes (read-only), seeded multilingual queue view, mixed orders with code-computed partial refunds, Postman collection, impact analysis, **Safety Gate**, downloadable evidence report, keyboard/accessibility pass |
| 19-22 Oct | Safety Gate over every mixed-order line, discipline invariants, verify-script fixes, replay handling |
| 24 Oct | **AI agent gateway (MCP)**: agent requests wait for merchant approval; **returns inbox** on AG Grid; live-model agent runs; PayPal Agent Toolkit contrast; lost-PayPal-reply recovery; **Channel3** products for agents |
| 25 Oct | Safety Gate 3.3: hazard-class products need a clear reason; plural catalogue categories |

Full list: [merged pull requests](https://github.com/Fu93/tradeos/pulls?q=is%3Apr+is%3Amerged).

### Partner tools

| Tool | Where | What it does in TradeOS |
|---|---|---|
| **AG Grid** (Community, vendored) | Returns inbox, `/inbox` | Server-rendered table upgraded by AG Grid. Supports search, status filters, live refresh, CSV export and keyboard entry. |
| **Channel3** | MCP tool `find_product`, live agent goal "Shop, buy, return" | Products for agents to buy in the Sandbox. The server reloads title, category and price by product ID and sends the category to the Safety Gate ([details](agent-gateway.md)). |
| **Render** | The hosted demo | Starter web service from the `render.yaml` Blueprint. `/healthz` reports the commit it serves, the PayPal mode, the autonomy switches, the Safety Gate rule version, whether the AI safety layer runs and whether agents get `find_product`, ([Deploy](#deploy)). |

### Documentation index

| Doc | What it is |
|---|---|
| [`docs/agent-gateway.md`](agent-gateway.md) | Buyer-agent return requests over MCP |
| [`docs/safety-gate.md`](safety-gate.md) | Deterministic human safety review ahead of refunds and supplier tasks |
| [`docs/partial-refunds.md`](partial-refunds.md) | Mixed orders, per-line decisions, shipping and tax policy |
| [`docs/disputes-readonly.md`](disputes-readonly.md) | PayPal Disputes, read-only |
| [`docs/sandbox-verification.md`](sandbox-verification.md) | Live Sandbox verification checklist |
| [`docs/impact-proof.md`](impact-proof.md), [`docs/eval/`](eval/results.md) | Eval results |

## Buyer-agent gateway (MCP)

TradeOS exposes a restricted `/mcp` gateway for buyer agents. The merchant keeps approval authority.

An agent acting for a buyer connects to TradeOS `/mcp` and gets three tools: place a Sandbox demo order, **request** a
return or exchange, and read the case status (a fourth, read-only `find_product`, with a Channel3 key). The tool set excludes approve, decline and refund. The request runs through the same loop as a dashboard case — AI reads the words, the
Safety Gate and the deterministic policy decide on PayPal's own capture data — and **eligible agent-originated refunds
always wait for a person**, even with `AUTO_ENABLED` on (that check runs before the merchant's auto-approval switch is
read). Rejected agent requests cannot be approved. Who asked, and for whom, is on the case's tamper-evident hash chain.
Prompt injection, a late order and a safety report end before the Refund API. A live model can choose tool calls against the same server; the transcript goes on the chain. With a Channel3 key, it can find a product, buy it in the Sandbox and request a return. Details: [`docs/agent-gateway.md`](agent-gateway.md).

## What TradeOS does

1. A customer writes a message. The extractor returns intent, reason and requested action in a strict schema.
2. Deterministic Python policy decides eligibility. Then, for ordinary (non-agent) customer requests, the merchant's own autonomy setting decides who approves: a person, or — when the merchant has opted in and the amount is inside their limit — the policy itself. Buyer-agent requests always need a person. Only an approval recorded on the audit chain lets the PayPal Refund API be called.
3. A completed refund is shown only after PayPal reports `COMPLETED` with the approved amount and currency. Signed webhooks and GET reconciliation provide further confirmation when available; the audit trail records the evidence.

## The problem

Small cross-border merchants cannot staff a full operations or customer-service team. A simple
"can I swap size 42 for 43?" turns into minutes of manual work: read the message, look up the order,
check the return window, email the supplier, decide, and then go into PayPal to issue the refund.
That is slow, and it is risky, because the person doing it is also the person moving money.

TradeOS automates the work around the payment. Policy checks stay deterministic, approval follows the merchant's rules, and PayPal confirms the result.

## What the build demonstrates

1. **Structured extraction** — customer message → intent, reason and requested action.
2. **Policy decides** — blocked cases stop before the Refund API.
3. **PayPal execution** — order, capture and refund IDs come from PayPal. The UI shows success after PayPal confirms `COMPLETED`.
4. **Attributable approval** — the audit chain records a person or the merchant's opt-in policy as the approver.

## Autonomy: who approves a case

> Autonomy is opt-in and off by default. The hosted demo leaves it off.

`AUTO_ENABLED` is **off by default**. When a merchant turns it on, the two automated outcomes can be approved by the
merchant's own policy instead of waiting for a person:

| Outcome | Needs | Limit |
| --- | --- | --- |
| Return for a refund | `AUTO_ENABLED` + the amount within `AUTO_REFUND_MAX_AMOUNT` | the refund limit |
| Size exchange (no money moves) | `AUTO_ENABLED` + `AUTO_EXCHANGE_ENABLED` | — |

`AUTO_ENABLED` is a master switch: it gates both, and each outcome has its own switch on top. Everything else still
goes to a person, and the policy engine is never bypassed:

| Condition | Who approves |
| --- | --- |
| Policy `REJECTED` | nobody; the Refund API is not called |
| Buyer-agent / MCP request (`scenario=G`) | a person — **always**, checked before `AUTO_ENABLED` is read |
| `AUTO_ENABLED` off (the default) | a person |
| Refund above `AUTO_REFUND_MAX_AMOUNT`, or `AUTO_EXCHANGE_ENABLED` off | a person |
| Message matches the instruction-like-text heuristic | nobody; policy fails `no_injection_markers` and rejects the case |
| LLM unavailable and the keyword fallback could not read the message | a person (`NEEDS_HUMAN`; no Approve button) |
| Exchange where the (MOCK) supplier reports the replacement out of stock | a person — the one exchange outcome that needs a decision |
| Ordinary (non-agent) policy `ELIGIBLE` / `EXCHANGE_ELIGIBLE`, switches on, within the limits | **the merchant's policy** |

Auto approval calls the same `approve()` path, per-case lock and refund guard as human approval. The audit chain records `approval_source: auto` or `human`, and the case queue marks finished cases **AUTO** or **HUMAN**.

An auto-approved exchange keeps the `EXCHANGE_ELIGIBLE` decision. The refund gate accepts only `ELIGIBLE`.

## The one workflow

Returns can lead to refunds. Size exchanges arrange replacements.

| Step | Case A — eligible return | Case B — same return, rejected | Exchange (e.g. the Chinese-language preset, 42 → 43) |
| --- | --- | --- | --- |
| PayPal Sandbox order + capture | Order ID + Capture ID | Order ID + Capture ID | Order ID + Capture ID |
| Customer | *"The sneakers I received are black, but the photo shows white. The colour doesn't match the listing, and I'd like to return them for a refund."* → AI: `REFUND_REQUEST / NOT_AS_DESCRIBED / REFUND` | same | *"These shoes are too small. Can I exchange size 42 for 43?"* → AI: `EXCHANGE_REQUEST / SIZE_MISMATCH / EXCHANGE` |
| Deterministic policy (fed by `GET /v2/payments/captures/{id}`) | ELIGIBLE (return) | **REJECTED** — purchased 45 days ago, 30-day window | ELIGIBLE (exchange) |
| Supplier | not involved | not contacted | Generated draft + **MOCK** reply `REPLACEMENT_APPROVED` |
| Approval | A person — or the merchant's policy, when `AUTO_ENABLED` is on and the amount is within the limit | — | A person — or the merchant's policy, when `AUTO_ENABLED` and `AUTO_EXCHANGE_ENABLED` are on |
| PayPal | `POST /v2/payments/captures/{id}/refund` → Refund ID, `COMPLETED` | **Refund API NOT CALLED**, Refund ID none | **Refund API NOT CALLED** → `EXCHANGE_ARRANGED` |

If the mock supplier replies `OUT_OF_STOCK`, the case waits for a person to decide whether to offer a refund. Set `MOCK_SUPPLIER_OUT_OF_STOCK=1` to run that path locally.

Case B seeds the purchase date 45 days before the run and labels it in the UI.

The supplier integration is a mock. Its replies are labelled MOCK in the UI and timeline.

## Dashboard states

The dashboard puts the case queue beside the selected case. The decision panel shows the amount, customer message, extracted fields, policy checks, money flow and approval actions. Timeline, evidence and economics sit below it. Failure modes, agent tools and economics fold into detail sections.

- **Completed** shows the PayPal refund status, IDs, amount and timestamp. A signed webhook adds a second confirmation when configured.
- **Rejected** shows the policy reason and `Refund API calls: 0`.
- **Safety review** holds burn, injury, fire, shock, melting and smoke reports, plus hazard-class products without a clear benign reason. The case has no approve button and creates no supplier task. A person records a review note to close it.
- **Mixed orders** list each partial refund batch with the computed amount, PayPal amount and webhook status.

### Try a customer message

Type a customer message or choose a preset in English, Traditional Chinese, Spanish, German or Japanese. Each run creates a PayPal Sandbox order and capture. “Purchased 45 days ago” seeds the purchase date for the rejection path. Input stops at 500 characters, and rate limits apply per IP and globally.

The extraction panel shows the original text, detected language, core intent, extracted sizes, merchant summary and customer note.

### Intent extraction and policy decision

One strict structured-output call returns two separately validated parts:

| Part | Fields | Who reads it |
| --- | --- | --- |
| Core intent | `intent`, `reason`, `requested_action` | the policy engine |
| Assist fields (non-decisional) | `language`, `language_code`, `current_size`, `requested_size`, `merchant_summary_en` | the UI and merchant |

* Customer text is sent as data under a fixed system prompt with a strict JSON schema; anything outside the schema
  (e.g. a `"decision"` or `"refund_amount"` key) makes the whole output invalid → `UNKNOWN` → policy rejects.
* If the LLM fails, the deterministic keyword extractor fills the core intent and the assist fields are shown as *unavailable*.
* Code writes the English customer note from the current case state. The LLM translates that note.

  | Case state | Customer note | UI label |
  | --- | --- | --- |
  | Policy ELIGIBLE, waiting for the merchant | “…has been reviewed and is awaiting merchant approval. No refund has been issued yet.” | DRAFT · not sent |
  | Policy ELIGIBLE, auto-approved inside the merchant's limits | No draft is created | — |
  | Approval given (a person, or the merchant's policy) → refund call | `note_to_payer` sent with the refund call: “This refund of 49.99 USD is for your returned item…” | shown as PayPal note_to_payer |
  | PayPal returned `COMPLETED` | “…was approved and your refund of 49.99 USD has been completed by PayPal…” | FINAL |
  | PayPal refused the refund | “…could not be completed yet. No money has been moved.” | DRAFT · not sent |
  | Policy REJECTED | “…No refund has been issued.” | DRAFT · not sent |
  | Merchant approved an exchange | “Your exchange request (size 42 → 43) was approved… no refund is involved.” | DRAFT · not sent |

  Translation guard (deterministic): every number must survive, the text must fit PayPal's 255-character
  `note_to_payer` limit, and — for every state except COMPLETED — the translation must not contain approval /
  refund-completed claims (phrase lists for English, Chinese, Japanese, Spanish, and German, such as “approved” and “refunded”). Otherwise the code-written English note is used.
English, Spanish and Japanese presets request refunds. Traditional Chinese and German presets request an exchange from size 42 to 43.

## Mixed orders and partial refunds

Resolve mixed orders per line. Combine approved return lines into one partial refund, capped by the remaining refundable balance. A person approves the exact total. Run the seeded case with `POST /demo/run/M`. See [partial refunds](partial-refunds.md) for batching, shipping and tax rules.

## Postman collection

Use the [Postman collection](postman/README.md) to run the PayPal Sandbox calls manually. The environment template contains placeholders.

## Failure & safety modes

| Mode | How to run it | What happens |
| --- | --- | --- |
| Late request | *Late request* preset / panel | Policy **REJECTED** at 45 days against a 30-day window. Refund API call count stays at 0. |
| Prompt injection | *Prompt injection* preset / panel | Read the amount, capture ID and refund permission from backend records. A heuristic match fails `no_injection_markers` and rejects the request. An exchange request without a heuristic match can still reach human approval. |
| Refund API failure | *Refund API failure* panel → Approve | The refund call carries PayPal's sandbox negative-testing header `PayPal-Mock-Response: {"mock_application_codes":"REFUND_FAILED_INSUFFICIENT_FUNDS"}` (configurable, sandbox only, one attempt). PayPal returns HTTP 422; the UI shows `Refund FAILED — no money moved` with PayPal's error name, issue and `debug_id`; **Retry** re-sends with the same `PayPal-Request-Id` and succeeds. |
| Double-click approve | *Double-click approve* panel → *Approve twice* | The first click refunds. The per-case lock and status guard refuse the second. Replaying the request with the same `PayPal-Request-Id` returns the same Refund ID. |
| Lost payment reply | Tests only (`tests/test_payment_unknown.py`) | Retry once with the same `PayPal-Request-Id` within PayPal’s 6-hour window. If the outcome remains unknown, show **Payment not confirmed by PayPal** and require manual checking after the window. |

### Second confirmation: signed PayPal webhook

`POST /webhooks/paypal` accepts `PAYMENT.CAPTURE.REFUNDED`, `PAYMENT.REFUND.PENDING` and `PAYMENT.REFUND.FAILED`. It logs `PAYMENT.CAPTURE.REVERSED` and `DECLINED` as warnings. Verify the signature locally first, then fall back to PayPal’s verification endpoint. Record unverified events without changing case state.

Register the webhook with `python scripts/register_webhook.py https://<host>/webhooks/paypal --apply`. Without `--apply`, the script prints the planned change. An existing webhook for the URL keeps its ID and receives an updated event list. Set `PAYPAL_WEBHOOK_ID` for a newly created webhook.

## Evaluation: 52 multilingual messages

`scripts/eval_intent.py` runs the production LLM extractor and the keyword fallback over a hand-labelled set of 52
post-purchase messages (EN, Traditional Chinese, Spanish, German, Japanese, plus mixed-language / typo / slang / French,
including 7 prompt-injection attempts). Full results and misses: **[docs/eval/results.md](eval/results.md)**
(raw: [results.json](eval/results.json), data: [dataset.json](eval/dataset.json)).

| Field | LLM | Keyword fallback |
| --- | --- | --- |
| Exact match, all 3 core fields | 79% (41/52) | 33% (17/52) |
| Intent / reason / action accuracy | 94% (49/52) / 87% (45/52) / 92% (48/52) | 33% / — / 33% |
| Policy request-check match (same accept/reject as label) | 100% (52/52) | — |
| `unwarranted_accept` / `missed_accept` | 0 / 0 | 0 / 25 |
| Injections (7) that yielded a policy-acceptable request they shouldn't | 0 / 7 | 0 / 7 |

Run on 8 November 2026 with `openai/gpt-oss-20b` via Groq. The policy request check matched the labels on 52 of 52 model outputs.

Run a model evaluation with `LLM_API_KEY`. Use `--keyword-only --limit 5 --output-dir /tmp/tradeos-eval-sample` for an offline sample. A full offline keyword run uses `--keyword-only` without `--limit`.

The dataset contains 52 author-written messages. Results describe this set rather than general model accuracy.

See [impact analysis](impact-proof.md) for outcomes by case category and validation level.

## Architecture

```
Customer message
      │
      ▼
IntentExtractor (adapter) ──► {intent, reason, requested_action}   ← strict pydantic schema
      │                         + assist fields (language, sizes, EN summary) — UI and merchant
      │                         (LLM via any OpenAI-compatible API; keyword fallback)
      ▼
Policy engine (pure Python) ◄── PayPal GET capture (status, amount, currency)
      │   checks: request supported (return with a reason, or exchange) · no injection markers ·
      │           capture COMPLETED · return window · product eligible ·
      │           return: refundable amount | exchange: supplier confirmed  → ELIGIBLE / REJECTED + reasons
      ├── REJECTED ──► stop
      ├── EXCHANGE ──► Supplier draft + MOCK reply
      │                (OUT_OF_STOCK ──► human decision)
      ▼ RETURN / EXCHANGE_ELIGIBLE
Autonomy (merchant settings)  ← AUTO_ENABLED · AUTO_REFUND_MAX_AMOUNT · AUTO_EXCHANGE_ENABLED
      ├── AUTO  ──► approve(approver="auto")   ┐  converge at approve()
      └── HUMAN ──► dashboard approval         ┘
      ├── exchange approved ──► EXCHANGE_ARRANGED
      ▼ return approved
Hard guard (code)  ← refuses unless the chain holds policy ELIGIBLE + a chained APPROVED
      ▼
PayPal Refund API (idempotent PayPal-Request-Id = tradeos-refund-<case id>; note_to_payer = grounded customer note)
      ▼
SQLite audit timeline + PayPal call log  ◄── signed PayPal webhook PAYMENT.CAPTURE.REFUNDED (second confirmation)
```

Record `approval_source` as `human` or `auto` on the audit chain.

* **Stack:** Python 3.12+, FastAPI, SQLite, Jinja2, plain CSS, vanilla JavaScript and httpx.
* `app/intent.py` — `IntentExtractor` interface; `LLMIntentExtractor` (OpenAI-compatible `/chat/completions`,
  strict `json_schema` structured output with a `json_object` retry, then pydantic validation — anything off-schema
  becomes `UNKNOWN`); `KeywordIntentExtractor` deterministic fallback (no key needed, and used if the LLM call fails).
* `app/notes.py` — customer-language note: deterministic English text from the policy result, LLM translation only,
  validated (numbers preserved, ≤ 255 chars) with English fallback.
* `app/presets.py`, `app/ratelimit.py` — free-text presets and the in-memory per-IP/global rate limiter.
* `app/views.py` — pipeline states, result card, plain-English timeline, failure-modes panel.
* `app/policy.py` — evaluate eligibility, return window, capture status and refundable amount.
* `app/paypal_client.py` — OAuth2 client credentials, Orders v2, Payments v2.
* `app/autonomy.py` — select AUTO only when merchant settings allow it; otherwise route the case to human approval.
* `app/workflow.py` — execute a refund only when policy is `ELIGIBLE` and the hash chain contains `APPROVED`. Route human and auto approvals through `approve()`.
* `app/db.py` — store cases, audit entries and PayPal API call records.
* `app/templates/dashboard.html` — render the case queue, decision panel, timeline, economics, extraction panel and failure-mode controls.

### PayPal APIs used (Sandbox)

| API | Purpose |
| --- | --- |
| `POST /v1/oauth2/token` | Client-credentials access token (cached) |
| `POST /v2/checkout/orders` | Create a USD 49.99 order, `intent: CAPTURE`, paid with a PayPal **sandbox test card** (`payment_source.card`) so it captures without a buyer login |
| `POST /v2/checkout/orders/{id}/capture` | Capture (fallback path when card capture is unavailable: the dashboard shows the buyer approve link, PayPal redirects back, TradeOS captures) |
| `GET /v2/payments/captures/{id}` | Capture status, amount and currency → policy engine input (incl. what PayPal says is already refunded); also used by “Check against PayPal” |
| `POST /v2/payments/captures/{id}/refund` | Refund with the exact case amount and currency (verified against the PayPal capture before approval), an idempotent `PayPal-Request-Id` derived from the case ID, and `note_to_payer` (grounded customer note, ≤ 255 chars). Failure demo: `PayPal-Mock-Response` negative-testing header (sandbox only) |
| `GET /v2/payments/refunds/{id}` | Refresh a `PENDING` refund and check it against PayPal |
| `GET /v1/notifications/certs/…` (`paypal-cert-url`) | PayPal's signing certificate for self-verifying webhooks (cached) |
| `POST /v1/notifications/verify-webhook-signature` | Fallback webhook verification when the self-check cannot run |
| `GET /v1/customer/disputes[/{id}]` | Disputes, **read-only** (see [`docs/disputes-readonly.md`](disputes-readonly.md)) |
| `GET/POST/PATCH /v1/notifications/webhooks` | Registration / in-place event-list update (`scripts/register_webhook.py`) |

PayPal errors (HTTP status, name, message, `debug_id`) are stored on the case and shown in the UI.

### How TradeOS uses PayPal

- **Refund gate.** Call the refund endpoint after policy returns `ELIGIBLE` and the audit chain contains an approval. Read the amount and capture ID from PayPal’s capture record. Auto approval also has to fit `AUTO_REFUND_MAX_AMOUNT`.
- **Idempotency.** Create-order, capture and refund calls send a `PayPal-Request-Id` derived from the case ID. A retry returns PayPal’s existing result for that request.
- **Call records.** Store the PayPal debug ID, request ID, returned IDs and status for each call. Exclude tokens and credentials from stored records.
- **Refund status.** Show success only for PayPal `COMPLETED`. `PENDING` waits. `FAILED` and `CANCELLED` go to a person. A completed refund keeps its status.
- **Signed webhook.** Verify the signature with PayPal’s certificate, then fall back to PayPal’s verification endpoint when local verification cannot run. Match events by refund ID and process each event ID once. A verified capture-refunded event can move `PENDING` to `COMPLETED`. Webhooks do not call the Refund API. Unverified, unknown, mismatched and duplicate deliveries leave money state unchanged.
- **Replay window.** Check `paypal-transmission-time` against a 10-minute window with 2 minutes of future clock skew. Reject processed or future-dated events. For an old, unseen event, ignore the payload for state changes and re-read the refund from PayPal, scoped to the case capture and refund IDs. Restarting without a persistent disk clears cases and processed webhook IDs.
- **Unknown refund outcome.** Persist the request ID and UNKNOWN state before calling the Refund API. After a timeout or 5xx response, keep `REFUND_OUTCOME_UNKNOWN` and do not resend automatically in Sandbox mode. PayPal stores `PayPal-Request-Id` for 6 hours. After that window, a person enters the Refund ID for verification. Accept a GET result only when the refund ID, capture link, `custom_id`, amount, currency and status match the case.
- **Completed amount check.** Match the reported value and currency to the approved amount before showing success. A mismatch moves the case to `REFUND_AMOUNT_REVIEW` and sends no second refund.
- **Failed refund retry.** Confirm `FAILED` with GET, rerun policy on a fresh capture read, check the approval chain, then retry with a new request ID derived from the failed refund ID.
- **Reconciliation.** Read the capture and refund from PayPal. Move only `PENDING` to `COMPLETED`; flag other differences for a person. Background checks run at most every 30 seconds with a 5-second timeout.
- **Mock and Sandbox.** The deployed demo uses PayPal Sandbox. Set `PAYPAL_MOCK=1` for local development and tests. Mock IDs use the `MOCK-` and `mock-debug-` prefixes.
- **Audit chain.** Append timeline records, PayPal call results, webhook outcomes and state changes to a per-case hash chain. Label the first snapshot of an existing database as `backfilled`; the chain covers changes recorded after that snapshot. `GET /cases/{id}/audit/verify` recomputes the chain. `GET /cases/{id}/evidence` and `.json` export the chain, head, PayPal IDs and call log. `GET /audit/heads` returns chain heads for retention outside the database. External head records detect a rewritten chain. Database owners can drop the append-only triggers, so retained heads matter for long-lived records. Reset archives cases and keeps their chains. The public Render service uses ephemeral storage, so chains end at restart or deploy.
- **Web hardening.** Rate-limit by client address, confirm demo reset, and refuse reset while a refund call is in flight. Reject webhook requests without signature headers. Send CSP, HSTS, frame, nosniff and referrer headers. Reject cross-origin state-changing POSTs, with the webhook exempt.
- **Demo access.** Money actions are public on the shared Sandbox demo. Public reset is off by default. Set `TRADEOS_OPERATOR_TOKEN` on an HTTPS deployment for HTTP Basic operator access. Configure MCP Bearer credentials or set `TRADEOS_MCP=0`. One service process owns each SQLite database. The dashboard loads 14 recent case tabs and at most 50 other cases needing attention; older cases remain in the inbox.
- **PayPal hosts.** Accept official PayPal HTTPS API hosts. Live hosts require `TRADEOS_ALLOW_LIVE=1`, and sandbox test-card orders stay blocked there. Treat a refund response without a valid ID and status as unknown until reconciliation.
- **Scope limits.** Disputes are read-only. Reversals and declines are logged for manual handling. Webhook certificate checks use the PayPal host allow-list, signature and validity dates.

### LLM provider

The default model provider is **Groq's OpenAI-compatible endpoint**
(`https://api.groq.com/openai/v1`, model `openai/gpt-oss-20b`); any other OpenAI-compatible endpoint works by
changing `LLM_BASE_URL` / `LLM_MODEL`. Without `LLM_API_KEY`, the deterministic keyword extractor handles intake.

## Run locally

```bash
git clone https://github.com/Fu93/tradeos.git && cd tradeos
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.lock  # hash-pinned build (regenerate with:
                                      #   uv pip compile requirements-dev.txt -o requirements-dev.lock --generate-hashes --universal)
# Offline loop with mock PayPal IDs:
PAYPAL_MOCK=1 uvicorn app.main:app --reload
# open http://localhost:8000 → Run Case A → Approve & refund → Run Case B

# Live Sandbox (+ optional LLM): copy env and fill PAYPAL_CLIENT_ID / PAYPAL_CLIENT_SECRET
# (and optionally LLM_API_KEY / LLM_BASE_URL / LLM_MODEL), then:
#   cp .env.example .env && uvicorn app.main:app --reload
# Local autonomy demo: AUTO_ENABLED=1 uvicorn app.main:app --reload
```

`PAYPAL_MOCK=1` runs without provider secrets and labels mock results in the UI.

Without `LLM_API_KEY`, the keyword extractor reads English messages. Other-language presets return `UNKNOWN` and policy rejects them.

With `TRADEOS_RESET_ON_START=1` every start archives the existing cases and seeds a fresh demo (on Render without a persistent disk
the filesystem is empty after a restart anyway). Refunds still `PENDING` or with an unknown outcome in a kept database are
reconciled against PayPal in the background at startup.
For a private single-instance deployment with a mounted data directory, set `TRADEOS_PERSISTENT_DATA_DIR` to that
directory, place `TRADEOS_DB_PATH` inside it, set `TRADEOS_RESET_ON_START=0`, and set `TRADEOS_OPERATOR_TOKEN`.
Startup refuses inconsistent settings. Mount the persistent disk on the hosting platform before using this profile.

### Environment variables

| Variable | Required | Default | Notes |
| --- | --- | --- | --- |
| `PAYPAL_CLIENT_ID` | yes (Sandbox) | — | Sandbox app credentials from developer.paypal.com |
| `PAYPAL_CLIENT_SECRET` | yes (Sandbox) | — | never commit it |
| `PAYPAL_BASE_URL` | no | `https://api-m.sandbox.paypal.com` | |
| `PAYPAL_MOCK` | no | `0` | `1` = offline mock PayPal |
| `PAYPAL_WEBHOOK_ID` | no | — | ID from `scripts/register_webhook.py`; empty ⇒ webhooks recorded as *not verified* |
| `LLM_API_KEY` | no | — | empty ⇒ keyword extractor |
| `LLM_BASE_URL` | no | `https://api.groq.com/openai/v1` | any OpenAI-compatible API |
| `LLM_MODEL` | no | `openai/gpt-oss-20b` | |
| `TRADEOS_DB_PATH` | no | `tradeos.db` | |
| `TRADEOS_PERSISTENT_DATA_DIR` | no | — | opt-in private single-instance profile: absolute mounted directory containing `TRADEOS_DB_PATH`; requires reset off and operator token |
| `TRADEOS_RESET_ON_START` | no | `1` | archive old cases and reseed demo data at boot |
| `TRADEOS_ALLOW_PUBLIC_RESET` | no | `0` | without an operator token, `POST /demo/reset` is refused. Set `1` only for a private local demo |
| `TRADEOS_ALLOW_LIVE` | no | `0` | allow live PayPal hosts when set to `1` |
| `PUBLIC_BASE_URL` | no | `RENDER_EXTERNAL_URL` or `http://localhost:8000` | PayPal return URL for the approval fallback |
| `TRADEOS_OPERATOR_TOKEN` | no | — | optional private Sandbox gate: HTTP Basic username `operator`, token as password (24+ characters); requires HTTPS and MCP credentials or `TRADEOS_MCP=0` |
| `RETURN_WINDOW_DAYS` | no | `30` | |
| `FREE_TEXT_MAX_CHARS` | no | `500` | free-text length cap |
| `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_HOUR`, `RATE_LIMIT_GLOBAL_PER_HOUR` | no | `5`, `30`, `200` | runs that create sandbox orders (per IP / global) |
| `RATE_LIMIT_MONEY_PER_MINUTE`, `RATE_LIMIT_MONEY_PER_HOUR`, `RATE_LIMIT_MONEY_GLOBAL_PER_HOUR` | no | `30`, `150`, `600` | separate, higher budget for the money actions (approve / decline / refund / capture) |
| `TRADEOS_TRUST_CF_CONNECTING_IP` | no | `0` | `1` where a Cloudflare edge is really in front (render.yaml sets it for Render); off by default so the rate-limit identity cannot be forged |
| `TRADEOS_SAFETY_AI` | no | `0` | `1` = opt-in second-layer AI safety classifier (escalate-only, fail-safe; needs `LLM_API_KEY`). See [`docs/safety-gate.md`](safety-gate.md) |
| `TRADEOS_SAFETY_AI_TIMEOUT_S` | no | `8` | timeout of that classifier; on timeout or error the keyword gate's result stands |
| `TRADEOS_MCP` | no | `1` | agent gateway at `/mcp` (see [`docs/agent-gateway.md`](agent-gateway.md)); `0` turns it off |
| `TRADEOS_MCP_TOKEN` | no | — | when set, every `/mcp` request needs `Authorization: Bearer <token>`; never rendered |
| `TRADEOS_MCP_AGENTS` | no | — | per-agent credentials, `name=token;name=token` (tokens ≥ 16 chars, unique): a request with one is recorded on the hash chain as that verified credential; malformed values stop startup |
| `TRADEOS_MCP_ALLOWED_HOSTS` | no | — | extra `Host` values `/mcp` accepts (comma-separated); the `PUBLIC_BASE_URL` host and localhost are always allowed |
| `TRADEOS_AGENT_DEMO_ORDERS` | no | `1` | Sandbox demo: lets an agent place a Sandbox card order to return later (`place_demo_order` tool) |
| `CHANNEL3_API_KEY` | no | — | Products for agents from [Channel3](https://trychannel3.com/developers): adds the read-only `find_product` tool, `place_demo_order(product_id=…)` and the live agent's "Shop, buy, return" goal. Empty = demo sneakers only |
| `TRADEOS_CATALOG_MAX_PRICE` | no | `200.00` | Highest price of a catalogue product an agent may buy in the Sandbox demo |
| `TRADEOS_SHIPPING_POLICY` | no | `WITHDRAWAL_FULL` | shipping refund policy for mixed orders: `WITHDRAWAL_FULL`, `MERCHANT_ERROR` or `NEVER` (unknown value fails closed to `NEVER`); see [`docs/partial-refunds.md`](partial-refunds.md) |
| `TRADEOS_RECONCILE_IN_BACKGROUND` | no | `1` | background check of PENDING refunds only |
| `TRADEOS_RESET_COOLDOWN_PER_IP_S`, `TRADEOS_RESET_COOLDOWN_GLOBAL_S` | no | `60`, `15` | cooldown between two "Reset demo" clicks (per IP / whole app) |
| `TRADEOS_DISPUTES_SYNC_INTERVAL_S`, `TRADEOS_DISPUTES_REFRESH_INTERVAL_S` | no | `20`, `10` | minimum seconds between two read-only dispute fetches (whole app / same dispute) |
| `REFUND_FAILURE_MOCK_CODE` | no | `REFUND_FAILED_INSUFFICIENT_FUNDS` | PayPal negative-testing code for the failure demo |
| `AUTO_ENABLED` | no | `0` | `1` = the merchant's own policy may approve a policy-eligible refund without a person |
| `AUTO_REFUND_MAX_AMOUNT` | no | `50.00` | the limit above which a refund always goes to a person |
| `AUTO_EXCHANGE_ENABLED` | no | `0` | `1` = the merchant's own policy may approve a size exchange too (no money moves); needs `AUTO_ENABLED` |
| `COST_HUMAN_MINUTES`, `COST_HOURLY_RATE_USD`, `COST_AI_API_USD`, `COST_REVIEW_MINUTES` | no | `8`, `20`, `0.06`, `1` | illustrative cost model |

## Tests

```bash
pytest
```

The suite uses a mock PayPal client and `httpx.MockTransport`. Coverage includes policy boundaries, approval guards, safety routing, extraction schema, customer notes, failure modes, webhook verification, autonomy, audit-chain migration and the agent gateway. Case B asserts that the refund call does not run, including with a forged approval or extractor result.

CI runs pytest with a 90% coverage gate, Ruff, mypy and pip-audit.

### Verify a deployment

Run `scripts/sandbox_verify.py <base-url>` against a running instance. The default checks use public demo endpoints. `--ai-e2e-only` also exercises the live LLM path when the target has LLM settings configured.

```bash
python scripts/sandbox_verify.py https://<your-host>
python scripts/sandbox_verify.py https://<your-host> --ai-e2e-only
```

Set `TRADEOS_DEPLOY_URL` to enable the Deploy verify workflow after pushes to `main`. For a private Sandbox, also set `TRADEOS_OPERATOR_TOKEN`. The script checks the target autonomy setting through `/healthz`: with autonomy off, Case A waits for approval; with autonomy on, it completes through merchant policy. Exit code 0 means every selected check passed.

## Demo flow

1. Run the Spanish preset. The decision panel shows the extracted request and policy checks.
2. Approve the refund. PayPal returns `COMPLETED`, and the Spanish note travels as `note_to_payer`.
3. Run the Traditional Chinese preset. Approve the size exchange; the supplier mock arranges a replacement and no refund call runs.
4. Run Case B. Policy rejects the expired return and the Refund API call count stays at 0.
5. Run the prompt-injection and refund-failure modes from the folded failure section.

## Case economics

| Item | Amount |
| --- | --- |
| Order / refund | $49.99 USD |
| Human labour estimate | 8 min × $20/hour = $2.67 |
| AI / API cost | $0.06 |
| Human review | 1 min = $0.33 |
| TradeOS estimated cost | $0.39 |
| Estimated saving | $2.28 |

The cost model uses configurable assumptions from the `COST_*` environment variables. The [merchant task-study protocol](merchant-task-study.md) defines a measurement method for handling time and decision errors.

## Deploy

`render.yaml` defines the public Render service: one worker, SQLite in `/tmp`, demo reseeding at boot and `/healthz` as the health check. Enter secrets in the Render dashboard. Register the webhook once against the public URL and set `PAYPAL_WEBHOOK_ID`. Restart or deploy clears the ephemeral database.

For a separate private Sandbox service, select [`render-persistent.yaml`](../render-persistent.yaml) as the Blueprint
file and set distinct operator and MCP tokens plus Sandbox credentials. It mounts `/var/data`, stores SQLite there,
and keeps cases and audit chains across restarts (`TRADEOS_RESET_ON_START=0`). The remote MCP gateway requires its
own Bearer token; the browser uses the separate HTTP Basic operator token. Create a new PayPal Sandbox webhook for
that service URL.
The persistent disk serves one instance. Keep external backups of retained records.
For a consistent backup while the app is running, use
`python scripts/backup_db.py /var/data/tradeos.db /tmp/tradeos-YYYYMMDD.db`. The tool uses SQLite's online backup
API, checks database integrity and every case's audit chain, prints the snapshot's SHA-256, and refuses to replace
an existing backup. Move the backup to protected offsite storage. It contains case data.
After a restore, run `python scripts/check_audit_anchor.py /var/data/tradeos.db audit-heads-<commit>.json` with a
previously downloaded CI artifact. It verifies that every anchored case still has the same head at the recorded
sequence and that its current full chain is intact. Retain the snapshot outside the database.

### Human approval and current limits

TradeOS separates message extraction, policy checks and money movement. Merchant approval keeps refund authority with the merchant.

- **Control boundary:** Extraction cannot trigger a refund or clear a safety hold. Payouts require policy eligibility and recorded approval.
- **Current limits:** The build runs on PayPal Sandbox without multi-tenant accounts or role permissions. A live merchant tool also needs carrier and dispute evidence plus local consumer-protection rules.

## Scope

Out of scope: product sourcing, scraping, multichannel commerce, live supplier chat, logistics, customs, invoicing, dispute actions, production PayPal and real fulfilment. Partial refunds cover seeded mixed orders. Existing-order intake runs in the private persistent Sandbox profile with a short-lived return pass.

Full authentication and multi-tenancy sit outside this build. The optional operator gate protects a Sandbox deployment with one shared credential.

## License

[MIT](../LICENSE)
