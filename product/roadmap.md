# Roadmap

Each item becomes a GitHub issue. Items marked (eval) must ship with a new case.

## Next
- [ ] Run the live Gemini eval and commit the scorecard
- [ ] Make medication co-medication questions conditional on question type, so "how many can I take" gets label-based guidance without a detour (eval)
- [ ] Replace keyword escalation with a tested classifier, keep keyword rules as a backstop (eval)
- [ ] Add paraphrase and misspelling cases ("my head is pounding") (eval)
- [ ] P95 latency and cost-per-conversation gates

## Later
- [ ] Multi-turn memory across sessions with explicit user controls
- [ ] Consent prompts as a first-class agent action ("May I use your sleep data?")
- [ ] Tool-calling version of the loop, compared against the explicit pipeline
- [ ] Human-rated rubric review process and inter-rater agreement
- [ ] Localization and region-aware escalation numbers
