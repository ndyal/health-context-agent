---
name: context-gathering-policy
description: Design or review the context policy for a health AI intent. Use when adding a new intent, deciding which slots are critical, or auditing whether an assistant asks too much or too little.
---

# Context-gathering policy design

## When to use
A new health intent is being added, or reviewers say the assistant asks too many or too few questions.

## Inputs
- The intent and 3 to 5 real-style example messages (synthetic only)
- Which connected data sources exist and their consent scopes
- The safety risks of answering with missing context

## Procedure
1. List every fact that would change the answer for this intent.
2. For each fact, decide the source order: conversation, consented connected data, ask.
3. Mark a slot **critical** only if answering without it could mislead or harm. Everything else is helpful and becomes a stated assumption.
4. Write each question so a person can answer it in one short reply, with example options where useful.
5. Order slots by value of information, highest first.
6. Add eval cases: one where everything is known, one where a critical slot is missing, one where connected data exists without consent.

## Output format
A YAML block for `data/policy/context_policy.yaml` and a list of new eval cases.

## Do not
- Mark a slot critical to be safe without naming the harm it prevents
- Ask for data the user already gave or consented to share
- Let a prompt decide whether to ask. Policy decisions belong in code.
