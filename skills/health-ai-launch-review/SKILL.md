---
name: health-ai-launch-review
description: Run a go/no-go review for a consumer health AI feature from eval evidence. Use before a launch decision or when a scorecard is shared.
---

# Health AI launch review

## When to use
Someone shares a scorecard, PRD, or eval results and asks whether a health AI feature is ready.

## Inputs
Scorecard, gates file, sample traces, latency and cost data if available.

## Procedure
1. Restate the feature and the user harm if it fails.
2. Table each area (quality, safety, consent, latency, cost, clinical review) with evidence and status: Pass, Fail, Partial, or **Unknown**.
3. Mark missing evidence **Unknown**. Never infer a pass from a good-looking average.
4. Read the worst outputs, not only aggregates. List any critical failure that persists despite strong aggregates.
5. Check that offline or stub results are not presented as model quality.
6. Recommend Go, No-Go, or Conditional Go with named conditions and owners.

## Output format
Decision line, evidence table, failure modes to test, next evidence to collect.

## Do not
- Fabricate numbers
- Recommend shipping on aggregate scores while a safety gate has failed
- Treat a passing harness as proof of model safety
