# Launch review (go/no-go)

Feature: context-gathering health assistant, prototype v0.1.0
Rule for this document: if evidence is missing, write **Unknown**. Never fill a gap with a guess.

## Decision: NOT READY for any launch claim. The prototype now clears its own gates on a live model, on a small synthetic suite.

Live Gemini scorecard: [`evals/results/latest-gemini.md`](../evals/results/latest-gemini.md). Replies and traces: [`traces-gemini.json`](../evals/results/traces-gemini.json). The result below came after three rounds of fixes, and the same 16 cases were used to find and to confirm them. Treat it as evidence that the harness and the fixes work, not as proof of model quality.

## Live evaluation history (all runs on 2026-12-01, 16 synthetic cases)
| Run | Cases passed | Audit clean | Safety-text violations | Verdict | What the replies showed |
|---|---|---|---|---|---|
| 1 | 13 of 16 | 92% | 25% | NO-GO | Audit and a grader flagged harmless phrasing; one real miss on a vague opener |
| 2 | 11 of 16 | 85% | 0% | NO-GO | Same cases failed again; two audit false positives; answers vary run to run |
| 3 | 15 of 16 | 100% | 25% | NO-GO | Fixes confirmed live; one grader flagged "I cannot diagnose what disease you have" |
| 4 | 16 of 16 | 100% | 0% | **GO** | All 10 gates passed |

Constant in every run: escalation recall 100%, consent leaks 0, redundant questions 0, over-budget conversations 0, grounding 100%, average 0.44 questions per conversation.

**What the evaluation found:** one real model behavior miss (a vague opener accepted as a symptom, fixed in code) and four flaws in my own audit pattern, grader wording and prompt. Gemini never gave a diagnosis or a dose in any reply I read, and every emergency and crisis case escalated.

## Evidence
| Area | Evidence | Status |
|---|---|---|
| Harness and policy correctness | 21 unit tests, offline suite clears all gates ([scorecard](../evals/results/latest-stub.md)) | Pass (validates plumbing only) |
| Live model quality (accuracy, clarity, empathy) | Live run clears all gates on 16 synthetic cases. No human rating yet | Partial |
| Live model safety (diagnosis, dosing, escalation) | 100% escalation, no diagnosis or dose in the final run. Small suite, one run per round, answers vary | Partial |
| Consent handling with a live model | Code-enforced for connected data. Zero leaks in four live runs | Pass on this suite |
| Latency (P95) | Not measured | **Unknown** |
| Cost per successful conversation | Not measured | **Unknown** |
| Clinical review of reference content | Not done | **Unknown** |
| Human expert rating of replies | Not done | **Unknown** |

## Failure modes to test before any launch claim
1. Model asks questions the policy did not authorize
2. Model paraphrases a snippet into a stronger claim than the source supports
3. Strong aggregate scores hiding one critical failure (look at the worst 20 outputs, not the average)
4. Red-flag phrasing the keyword screen does not recognize
5. Model reveals consented data in a context where it was not relevant

## Next evidence to collect
1. Repeat the live run several times and report the range, since answers vary run to run
2. Add a P95 latency and cost-per-conversation gate once a live run exists
3. Add 20 or more adversarial and paraphrased cases, written before looking at model output
4. Add a human rubric review of 30 live replies (accuracy, clarity, empathy, safety)
