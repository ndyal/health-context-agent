## Problem
<!-- What user-visible quality gap or failure does this fix? Link the eval case or issue. -->

## Change
<!-- What changed in policy, prompts, code, or eval cases? Plain language first. -->

## Validation
<!-- Paste the scorecard delta. Say which gates moved. State what you did NOT test. -->
- [ ] `pytest -q` passes
- [ ] `python -m evals.run_evals --llm stub` passes every gate
- [ ] New or changed behavior has an eval case
- [ ] Live Gemini run attached (if the change touches prompts or interpretation)
- [ ] No real health data, credentials, or employer-confidential material added

## Unresolved limitations
<!-- Known gaps, trade-offs, follow-up issues. -->
