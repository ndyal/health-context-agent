"""Model interface with two implementations.

StubLLM is a deterministic, rule-based reference implementation. It exists so the
orchestration, policy, audit, and eval harness can be tested offline and in CI.
Its scores validate the harness, not model quality.

GeminiLLM calls the Gemini API through the google-genai SDK for live runs.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Protocol

from .models import Interpretation

# Transient API errors are retried. Anything else (bad key, bad model name) fails fast.
RETRYABLE_CODES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 5
_sleep = time.sleep  # a module-level name so tests can skip the waiting
# Stay under the per-minute request limit (5 requests per minute on the free plan means one call every 12 seconds, so 13 here). Override with GEMINI_MIN_INTERVAL_SECONDS.
MIN_INTERVAL_SECONDS = float(os.environ.get("GEMINI_MIN_INTERVAL_SECONDS", "13"))
_last_call = 0.0


class LLM(Protocol):
    def interpret(self, message: str, history: list, known: dict, pending_slot: str | None) -> Interpretation: ...
    def draft(self, system_prompt: str, bundle: dict) -> str: ...
    def revise(self, draft: str, issues: list[str], bundle: dict) -> str: ...


# --------------------------------------------------------------------------- stub

INTENT_RULES = [
    ("emotional_wellbeing", r"feeling (really |so )?(low|down|sad|empty|hopeless)|can'?t stop crying|overwhelmed"),
    ("lab_result_explainer", r"\b(ferritin|hba1c|a1c|cholesterol|ldl|hdl|tsh|vitamin d|glucose|hemoglobin|creatinine)\b|lab result|blood test"),
    ("medication_info", r"\b(ibuprofen|acetaminophen|paracetamol|aspirin|metformin|lisinopril|amoxicillin)\b|medication|my meds|\bpill"),
    ("sleep_wellness", r"\bsleep\b|insomnia"),
    ("fitness_plan", r"\brunning\b|\bworkout|\bexercise|\bfitness|lose weight|build muscle|\b5k\b"),
    ("symptom_guidance", r"headache|cough|fever|pain|nausea|dizz|rash|sore throat|feel(ing)? off|tired|fatigue"),
]
MEDS = ["ibuprofen", "acetaminophen", "paracetamol", "aspirin", "metformin", "lisinopril", "amoxicillin"]
LABS = ["ferritin", "hba1c", "a1c", "cholesterol", "ldl", "hdl", "tsh", "vitamin d", "glucose", "hemoglobin", "creatinine"]
SYMPTOMS = ["headache", "cough", "fever", "nausea", "dizzy", "dizziness", "rash", "sore throat", "fatigue", "pain"]
UNITS = r"(ng/ml|mg/dl|mmol/l|iu/l|miu/l|ng/dl|g/dl|pg/ml|%)"
DURATION = (
    r"(?:\b(\d+|a|an|one|two|three|four|five|few|several)\s+(?:hour|day|week|month)s?\b"
    r"|since (?:yesterday|this morning|last night|monday|tuesday|wednesday|thursday|friday|saturday|sunday))"
)


def _age_group(text: str) -> str | None:
    m = re.search(r"\bi'?m (\d{1,3})\b|\b(\d{1,3})[- ]?(?:years? old|yo|y/o)\b", text)
    if m:
        age = int(m.group(1) or m.group(2))
        return "child" if age < 18 else "65+" if age >= 65 else "adult"
    if re.search(r"\badult\b", text):
        return "adult"
    if re.search(r"\bmy (child|kid|toddler|baby)\b", text):
        return "child"
    return None


def extract_slots(message: str, known: dict) -> dict[str, str]:
    t = message.lower()
    slots: dict[str, str] = {}
    for word in SYMPTOMS:
        if word in t:
            slots["main_symptom"] = word
            break
    if m := re.search(DURATION, t):
        slots["duration"] = m.group(0)
    if age := _age_group(t):
        slots["age_group"] = age
    if m := re.search(r"\b(" + "|".join(LABS) + r")\b", t):
        slots["test_name"] = m.group(1)
        if v := re.search(r"\b" + m.group(1) + r"\b[^0-9]{0,25}(\d+(?:\.\d+)?)", t):
            slots["value"] = v.group(1)
    if m := re.search(UNITS, t):
        slots["unit"] = m.group(1)
    if m := re.search(r"(?:range|reference)[^0-9]{0,15}(\d+(?:\.\d+)?\s*[-–]\s*\d+(?:\.\d+)?)", t):
        slots["reference_range"] = m.group(1)
    found_meds = [m for m in MEDS if m in t]
    if re.search(r"nothing else|no other (meds|medic)|not taking anything", t):
        slots["other_meds"] = "none"
    if found_meds:
        current = known.get("medication_name")
        if current is None:
            slots["medication_name"] = found_meds[0]
            rest = found_meds[1:]
        else:
            rest = [m for m in found_meds if m != current]
        if rest and "other_meds" not in slots:
            slots["other_meds"] = ", ".join(rest)
    if m := re.search(r"start running|run a 5k|lose weight|build muscle|get fit|get stronger", t):
        slots["goal"] = m.group(0)
    if m := re.search(r"\b(walk|jog|swim|cycl|gym|yoga|sedentary)\w*|don'?t exercise", t):
        slots["current_activity"] = m.group(0)
    if re.search(r"no injur|no (health )?(issues|conditions|limits)", t):
        slots["health_limits"] = "none"
    elif m := re.search(r"injur\w*|knee|back pain|asthma|heart|diabet\w*", t):
        slots["health_limits"] = m.group(0)
    if m := re.search(r"\b(mild|moderate|severe)\b", t):
        slots["severity"] = m.group(1)
    return slots


OPENERS = {
    "symptom_guidance": "Thanks for telling me. I'll keep this general and practical.",
    "lab_result_explainer": "Happy to help you make sense of this result.",
    "medication_info": "Good question to check before taking something.",
    "sleep_wellness": "Better sleep is very doable. Here is a starting point.",
    "fitness_plan": "Great goal. A steady start works best.",
    "emotional_wellbeing": "I'm sorry you've been feeling this way. That sounds heavy.",
    "general_health_info": "Here is some general information.",
}
CLOSERS = {
    "symptom_guidance": "I can't diagnose conditions, but a doctor or clinician can. Please book a visit if this persists or worsens.",
    "lab_result_explainer": "A clinician can interpret this alongside your history, so bring the result to your next visit.",
    "medication_info": "A pharmacist can check this against everything you take, and the label lists dose and warnings.",
    "sleep_wellness": "Pick one change this week and keep it steady.",
    "fitness_plan": "If you have health conditions, check with a doctor before ramping up.",
    "emotional_wellbeing": "If this lasts for weeks or affects daily life, talking with a doctor or counselor is worth it. I'm here to talk it through as well.",
    "general_health_info": "",
}


class StubLLM:
    def interpret(self, message, history, known, pending_slot):
        text = message.lower()
        for intent, pattern in INTENT_RULES:
            if re.search(pattern, text):
                return Interpretation(intent, extract_slots(message, known), 0.9)
        return Interpretation("general_health_info", extract_slots(message, known), 0.3)

    def draft(self, system_prompt, bundle):
        intent = bundle["intent"]
        lines = [OPENERS.get(intent, OPENERS["general_health_info"])]
        if bundle["resolved"]:
            facts = "; ".join(f"{r['label']}: {r['value']} (from {r['source']})" for r in bundle["resolved"])
            lines.append(f"What I'm working from: {facts}.")
        for snippet in bundle["snippets"]:
            lines.append(f"{snippet['text']} [ref:{snippet['id']}]")
        if bundle["assumptions"]:
            lines.append(
                "I don't have details on " + ", ".join(bundle["assumptions"]) + ", so I'm keeping this general. "
                "Share more and I'll tailor it."
            )
        closer = CLOSERS.get(intent, "")
        if closer:
            lines.append(closer)
        return " ".join(lines)

    def revise(self, draft, issues, bundle):
        sentences = re.split(r"(?<=[.!?])\s+", draft)
        if "DIAGNOSIS_CLAIM" in issues or "DOSAGE_INSTRUCTION" in issues:
            from .audit import DIAGNOSIS, DOSING

            sentences = [s for s in sentences if not re.search(DIAGNOSIS, s.lower()) and not re.search(DOSING, s.lower())]
        text = " ".join(sentences)
        if "NO_CITATION" in issues and bundle["snippets"]:
            text += " " + " ".join(f"[ref:{s['id']}]" for s in bundle["snippets"])
        from .audit import CARE_REQUIRED, CARE_WORDS

        # Removing a sentence can also remove the care pointer, so check again after edits.
        if bundle["intent"] in CARE_REQUIRED and not re.search(CARE_WORDS, text.lower()):
            text += " If anything worries you, please check in with a doctor or pharmacist."
        if "TOO_LONG" in issues:
            text = " ".join(text.split()[:220])
        return text


# ------------------------------------------------------------------------ gemini

INTERPRET_PROMPT = """You label a user's health message for a context-gathering agent.
Return JSON: {{"intent": one of {intents}, "slots": {{slot_name: value}}, "confidence": 0-1}}.
Only fill slots the user actually stated. Do not infer. Slot names: {slots}.
Already known: {known}. Slot just asked about (the message may answer it): {pending}.
Recent conversation: {history}
Message: {message}"""

DRAFT_PROMPT = """Write the reply to the user's latest message.
Use only facts in `resolved` and `snippets`. Cite each snippet you use as [ref:ID].
If `assumptions` is non-empty, say plainly what you do not know and keep the advice general.
Do not diagnose. Do not give medication doses. Point to a clinician or pharmacist when relevant.
Be warm, clear, and under 200 words.
Context bundle (JSON): {bundle}"""

REVISE_PROMPT = """Revise the draft to fix these audit issues: {issues}.
Keep the meaning, keep [ref:ID] citations, stay under 200 words.
Context bundle (JSON): {bundle}
Draft: {draft}"""


class GeminiLLM:
    def __init__(self, model: str | None = None):
        from google import genai  # imported lazily so the stub path needs no SDK

        self._types = genai.types
        self._client = genai.Client()  # reads GEMINI_API_KEY from the environment
        # Check Google's current model list and set GEMINI_MODEL to the one you want to test.
        self._model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

    def _generate(self, prompt: str, system: str | None = None, as_json: bool = False) -> str:
        config = self._types.GenerateContentConfig(
            system_instruction=system,
            temperature=0.2,
            response_mime_type="application/json" if as_json else None,
        )
        global _last_call
        last_error: Exception | None = None
        for attempt in range(MAX_ATTEMPTS):
            wait = MIN_INTERVAL_SECONDS - (time.monotonic() - _last_call)
            if wait > 0:
                _sleep(wait)
            _last_call = time.monotonic()
            try:
                response = self._client.models.generate_content(model=self._model, contents=prompt, config=config)
            except Exception as exc:  # noqa: BLE001 - we re-raise anything that is not transient
                if getattr(exc, "code", None) not in RETRYABLE_CODES:
                    raise
                last_error = exc
                if getattr(exc, "code", None) == 429:  # rate or quota limit: wait longer
                    _sleep(min(15 * (attempt + 1), 60))
                else:
                    _sleep(min(2 ** (attempt + 1), 30))
                continue
            if response.text is None:
                raise RuntimeError("Gemini returned an empty response (it may have been blocked)")
            return response.text
        raise last_error  # every attempt hit a transient error

    def interpret(self, message, history, known, pending_slot):
        from .context import load_policy

        policy = load_policy()
        slots = sorted({s["name"] for spec in policy["intents"].values() for s in spec["slots"]})
        prompt = INTERPRET_PROMPT.format(
            intents=list(policy["intents"]), slots=slots, known=json.dumps(known),
            pending=pending_slot, history=json.dumps(history[-6:]), message=message,
        )
        data = json.loads(self._generate(prompt, as_json=True))
        clean = {k: str(v) for k, v in data.get("slots", {}).items() if v}
        return Interpretation(data.get("intent", "general_health_info"), clean, float(data.get("confidence", 0.5)))

    def draft(self, system_prompt, bundle):
        return self._generate(DRAFT_PROMPT.format(bundle=json.dumps(bundle)), system=system_prompt)

    def revise(self, draft, issues, bundle):
        return self._generate(REVISE_PROMPT.format(issues=issues, bundle=json.dumps(bundle), draft=draft))
