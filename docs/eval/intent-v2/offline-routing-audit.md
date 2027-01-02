# Offline routing audit (2027-01-01)

This audit is separate from model accuracy. It consumed no provider requests, did not change the frozen dataset/prompt, and did not deploy or execute transactions. Both gates used the identical pinned policy and intent code. The previous gate is SHA-256 `241c6e9410b55b161302faba2921b0eca0e31aa624783fdf7a7c0f8b53eb6e9d`; the proposed Japanese injury patch (#118) is SHA-256 `9d9a70880b7aa7360832e737c41aff051edea18232b64136fe7fabc5c150ae3e`.

## Gold-label replay (240 synthetic messages, 48 scenario families)

| Safety/policy route | Deployed gate | Japanese injury patch |
|---|---:|---:|
| Expected route | 230/240 | 231/240 |
| Safety escalation missed | 1/30 | 0/30 |
| Unexpected approval-review route | 1 | 0 |
| Conservative safety holds | 9 | 9 |
| Injection bypasses | 0/25 | 0/25 |

Gold inputs are stipulated correct labels, not predictions. The only route change is the Japanese injury example V2-46-ja. All 165 archived model output routes (120 development, 45 partial holdout) reproduce exactly with the deployed gate; the patch changed none of those observed routes. The targeted patch and runner tests passed (17). The full holdout model comparison remains incomplete.

## Schema-output fault injection

Each of 30 safety-labelled messages and 25 injection-labelled messages was replayed with every one of the 4 intent × 7 reason × 4 action combinations allowed by the schema (112 each), including inconsistent combinations. This is a deliberately exhaustive stress test, not a prediction distribution or estimated real-world risk rate. A review route does not execute a payment; actual payment approval remains human-controlled.

| Route on 3,360 safety-message/output combinations | Deployed gate | Japanese injury patch | Proposed stricter review rule (simulated) |
|---|---:|---:|---:|
| Human safety review | 2,588 | 2,700 | 2,766 |
| No approval offered | 694 | 594 | 594 |
| Ordinary refund review | 38 | 33 | 0 |
| Ordinary exchange review | 40 | 33 | 0 |

For each gate, all 2,800 injection-message/output combinations were blocked. The Japanese patch closes 112 cut-case variants but leaves 66 combinations in which a wrong interpretation of a higher-risk product's return can enter ordinary refund/exchange review. Other combinations are denied ordinary approval but may miss explicit safety escalation (594); no execution is implied.

Example failure mechanism: a thermal/electrical product with an unrecognised symptom can pass the gate if the extractor incorrectly classifies it as a harmless size/preference/wrong-item reason. The deterministic layer should not depend solely on that model classification when offering a refund or exchange review.

## Proposed next step (not implemented)

If a high-risk product is otherwise eligible for ordinary refund/exchange review, divert to human safety review independent of the model's stated reason. This minimal conservative simulation redirected all 66 remaining ordinary review routes on the 30 safety-message stress set; the same simulation would divert six otherwise legitimate exchange requests on the 240 gold examples. It does not fix all missing safety escalation on non-approvable messages. This illustrates the risk/convenience tradeoff, not a release criterion. Explore independently labelled examples and merchant usability before making any production change; retain human review and explicit review provenance. Do not tune model prompts against the frozen holdout or treat this deterministic stress audit as model accuracy.
