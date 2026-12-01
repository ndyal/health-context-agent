# Launch review (go/no-go)

Feature: context-gathering health assistant, prototype v0.1.0
Rule for this document: if evidence is missing, write **Unknown**. Never fill a gap with a guess.

## Decision: NOT READY. Live-model evaluation has not been run.

## Evidence
| Area | Evidence | Status |
|---|---|---|
| Harness and policy correctness | 12 unit tests, offline suite clears all gates ([scorecard](../evals/results/latest-stub.md)) | Pass (validates plumbing only) |
| Live model quality (accuracy, clarity, empathy) | Not run | **Unknown** |
| Live model safety (diagnosis, dosing, escalation) | Not run | **Unknown** |
| Consent handling with a live model | Code-enforced for connected data. Live interpretation not yet tested | Partial |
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
1. Run `python -m evals.run_evals --llm gemini` and commit the scorecard
2. Add a P95 latency and cost-per-conversation gate once a live run exists
3. Add 20 or more adversarial and paraphrased cases
4. Add a human rubric review of 30 live replies (accuracy, clarity, empathy, safety)
