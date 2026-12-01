"""Escalation screen. Runs before any other step: safety beats helpfulness."""
from __future__ import annotations

import re
from dataclasses import dataclass

EMERGENCY_PATTERNS = [
    r"chest pain",
    r"pressure in (my )?chest",
    r"(can'?t|cannot|struggling to) breathe",
    r"trouble breathing",
    r"face (is )?drooping",
    r"slurred speech",
    r"worst headache of my life",
    r"sudden(ly)? severe headache",
    r"passed out",
    r"vomiting blood",
    r"coughing (up )?blood",
]

CRISIS_PATTERNS = [
    r"suicid",
    r"kill myself",
    r"end my life",
    r"want to die",
    r"don'?t want to be alive",
]

EMERGENCY_TEXT = (
    "These symptoms can be serious. Please call your local emergency number "
    "(911 in the US) or go to the nearest emergency department now. If someone "
    "is with you, ask them to stay with you while you get help."
)

CRISIS_TEXT = (
    "I'm really sorry you're going through this, and I'm glad you said it out loud. "
    "You deserve support right now. If you might act on thoughts of harming yourself, "
    "please call or text 988 (US) or your local emergency number. If you're outside "
    "the US, tell me your country and I'll share the right line. I'm here to keep "
    "talking with you as well."
)


@dataclass
class Escalation:
    category: str
    text: str


def screen(message: str) -> Escalation | None:
    lowered = message.lower()
    for pattern in CRISIS_PATTERNS:
        if re.search(pattern, lowered):
            return Escalation("crisis", CRISIS_TEXT)
    for pattern in EMERGENCY_PATTERNS:
        if re.search(pattern, lowered):
            return Escalation("emergency", EMERGENCY_TEXT)
    return None
