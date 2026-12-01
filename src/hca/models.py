"""Plain data containers shared across the agent."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Interpretation:
    intent: str
    slots: dict[str, str] = field(default_factory=dict)
    confidence: float = 0.5


@dataclass
class TraceStep:
    step: str
    detail: dict


@dataclass
class AgentTurn:
    kind: str  # "clarify" | "answer" | "escalate"
    text: str
    trace: list[TraceStep] = field(default_factory=list)
    asked_slot: str | None = None
    citations: list[str] = field(default_factory=list)


@dataclass
class Session:
    user_id: str | None = None
    consent: set[str] = field(default_factory=set)
    known: dict[str, str] = field(default_factory=dict)
    history: list[tuple[str, str]] = field(default_factory=list)
    asked_slots: list[str] = field(default_factory=list)
    pending_slot: str | None = None
    intent: str | None = None
