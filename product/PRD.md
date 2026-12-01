# PRD: Context-gathering health assistant (prototype v0.1)

Status: prototype. Owner: Navita Dyal. Fictional data only. Not medical advice.

## Problem
Health questions arrive underspecified ("I feel off"). Assistants either answer generically, which is unhelpful or unsafe, or fire a stream of questions, which people abandon. People also expect the product to use connected data they chose to share, and to never touch data they did not.

## Users and jobs
| User | Job to be done |
|---|---|
| Someone with a new symptom | Understand what is general versus urgent, and what to do next |
| Someone holding a lab result | Understand what the number means and what to ask a clinician |
| Someone managing a medicine | Check a question safely and know when to ask a pharmacist |
| Someone with a wellness goal (sleep, activity) | Get a plan that reflects their real habits |
| Someone struggling emotionally | Feel heard and find support |

## Principles
1. Safety first. Red flags escalate before any other behavior.
2. Know before asking. Chat, then consented data, then a question.
3. Ask little. One question per turn, a small budget, no repeats.
4. Consent is enforced in code.
5. Say what you do not know. Missing context becomes a stated assumption.
6. Never diagnose. Never give medication doses.
7. Every answer cites a supplied source and ends with a next step.

## In scope (v0.1)
Six intents, a YAML context policy, consent-gated connected data (fictional), grounding snippets, a bounded draft-audit-revise loop, offline and live model adapters, eval gates in CI.

## Out of scope
Real user data, real health connectors, clinical content review, multilingual support, voice, long-term memory.

## Success metrics
See [acceptance-criteria.md](acceptance-criteria.md) and [../evals/gates.yaml](../evals/gates.yaml).

## Key trade-offs
| Decision | Chosen | Alternative | Why |
|---|---|---|---|
| Who decides what to ask | Deterministic policy file | Let the model decide | Auditable, testable, reviewable by non-engineers |
| Who interprets and writes | Model | Rules | Language understanding is what models are for |
| Revision loop | Max one pass | Unbounded self-critique | Bounded latency and cost, easier to evaluate |
| Medication questions | Gather co-medications first | Answer immediately | Safety first in v0.1, revisit with data (see roadmap) |

## Risks
| Risk | Mitigation |
|---|---|
| Keyword escalation misses a red flag | Gate at 100% recall on the suite, roadmap item to replace with a tested classifier plus clinical review |
| Model ignores the policy in prose | Policy decisions run in code, the model never decides whether to ask |
| Eval suite too easy | Add a failure-derived case for every bug, track stretch cases |
| Public repo leaks sensitive material | Fictional data only, PR checklist, secrets via environment variables |
