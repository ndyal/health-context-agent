"""Context gathering: decide what we already know, what we can fetch, and what to ask.

Source order for every slot:
  1. the conversation (the user already said it)
  2. connected data the user consented to share (profile, wearable, labs, medications)
  3. ask the user, but only if the slot is critical and the question budget allows
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .tools import DATA, ProfileStore

POLICY_PATH = DATA / "policy" / "context_policy.yaml"


def load_policy(path: Path | None = None) -> dict:
    return yaml.safe_load((path or POLICY_PATH).read_text())


@dataclass
class ContextPlan:
    resolved: list[dict] = field(default_factory=list)
    missing_critical: list[str] = field(default_factory=list)
    missing_helpful: list[str] = field(default_factory=list)
    blocked_by_consent: list[str] = field(default_factory=list)

    def summary(self) -> dict:
        return {
            "resolved": {r["slot"]: r["source"] for r in self.resolved},
            "missing_critical": self.missing_critical,
            "missing_helpful": self.missing_helpful,
            "blocked_by_consent": self.blocked_by_consent,
        }


def intent_spec(policy: dict, intent: str) -> dict:
    return policy["intents"].get(intent) or policy["intents"]["general_health_info"]


def plan_context(
    policy: dict,
    intent: str,
    known: dict[str, str],
    store: ProfileStore,
    user_id: str | None,
    consent: set[str],
) -> ContextPlan:
    plan = ContextPlan()
    scope_labels = policy["consent_scopes"]
    for slot in intent_spec(policy, intent)["slots"]:
        name = slot["name"]
        if name in known:
            plan.resolved.append(
                {"slot": name, "label": slot["label"], "value": known[name], "source": "this chat"}
            )
            continue
        found = False
        if user_id and slot.get("profile_field"):
            value, status = store.read(user_id, slot["profile_field"], consent, slot["consent_scope"])
            if status == "ok":
                text = ", ".join(map(str, value)) if isinstance(value, list) else str(value)
                plan.resolved.append(
                    {
                        "slot": name,
                        "label": slot["label"],
                        "value": text,
                        "source": f"your connected {scope_labels[slot['consent_scope']]}",
                    }
                )
                found = True
            elif status == "no_consent":
                plan.blocked_by_consent.append(name)
        if not found:
            (plan.missing_critical if slot.get("critical") else plan.missing_helpful).append(name)
    return plan


def question_for(policy: dict, intent: str, slot_name: str) -> str:
    for slot in intent_spec(policy, intent)["slots"]:
        if slot["name"] == slot_name:
            return slot["question"]
    return "Can you tell me a bit more?"


def label_for(policy: dict, intent: str, slot_name: str) -> str:
    for slot in intent_spec(policy, intent)["slots"]:
        if slot["name"] == slot_name:
            return slot["label"]
    return slot_name
