# TradeOS | When should a returns desk stop?

A refund request and a size exchange can mention the same damaged shoe. The merchant needs to know what the customer wants, whether the order qualifies and what actually happened to the payment. Each question needs different evidence.

## 1. Read the message

[The extractor](../app/intent.py) proposes three fields. A strict schema limits the vocabulary. It cannot guarantee that a plausible label is correct. In [message m04](eval/results.md#every-llm-miss), the model read a tracking question correctly but chose UNKNOWN where the author labelled the reason OTHER. That counts as an exact-match miss, even though both routes avoid a refund.

The [52 messages](eval/dataset.json) and [one recorded run](eval/results.json) support 49 correct intents and 41 exact triples, versus 17 exact triples for the English keyword fallback. Both the language coverage and the author's labelling decisions affect the comparison.

## 2. Check eligibility and safety separately

[The policy engine](../app/policy.py) checks a payment record, return window, product eligibility and refundable balance or supplier confirmation. The [request check](../scripts/eval_intent.py) fixes those other inputs to eligible values. Its 52/52 agreement measures only whether the extracted request passes that one gate. Two different eligible actions can both pass.

A safety signal can add a review even if the request otherwise qualifies. The optional classifier cannot clear a rule-based hold. That preserves deterministic warnings and their false alarms.

| Frozen evidence | Rules | Model | Either layer flags |
|---|---:|---:|---:|
| Missed escalations on 83 authored positives | 46 | 2 | 1 |
| False alarms on 82 authored negatives | 10 (12.2%) | 0 | 10 (12.2%) |
| Missed escalations on 100 CPSC positives | 34 | 4 | 3 |

[Authored results](eval/safety_ai_results.json) · [Real incident results](eval/cpsc_real_text_results.json) · [Why the current rules miss 33](../tests/test_cpsc_eval_data.py)

The CPSC sample has zero negative labels, so its false-positive rate is undefined. The current rule replay catches one additional report after a plural-category fix. The historical model and combined columns remain frozen. The authored sample cannot estimate the interruption rate in a merchant's inbox.

## 3. Verify the action

[Eight synthetic workflow scenarios](../tests/test_replay_evidence.py) use the default keyword reader and a mock payment client. Pair the same return with an in-window and expired order. Only the approved in-window refund should call the mock once. An approved exchange arranges a replacement. A late injury report still reaches safety review. These checks exercise the software with known outcomes. A production study would need observed settlement records and independently reviewed decisions.

## Reproduce and extend

Run `python scripts/replay_evidence.py` from the repository root. It reads saved predictions, recomputes scores and reruns current deterministic rules without writing results. A missing denominator appears as JSON `null`.

For a repeatability study, keep the model, provider, prompt, dataset order and decoding configuration fixed. Save each fresh run of `scripts/eval_intent.py --output-dir PATH` in a different directory. That command calls a provider and may incur costs. Compare the saved files offline with `python scripts/replay_evidence.py run1/results.json run2/results.json`. The comparison reports messages whose predictions changed per field, rejects duplicate timestamps and refuses fallback results. Distinct timestamps alone cannot establish independence.

For external validation, ask a second author to write and label unseen messages before seeing predictions. Keep ordinary enquiries alongside risk cases, preserve disagreements and freeze order context and intended action separately. Report both false alarms and misses by cohort. Keep identifiable cases outside this repository. The [merchant study](merchant-task-study.md) describes a separate timed exercise.
