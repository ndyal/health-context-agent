"""The agent loop.

Each user turn runs a bounded pipeline and records a trace of every decision:

  safety screen -> interpret -> plan context -> (ask | ground -> draft -> audit -> revise) -> respond

The loop is bounded on purpose: at most one question per turn, a session-level question
budget, and at most one revision pass. Bounded loops are easier to evaluate and to trust.
"""
from __future__ import annotations

import re
from pathlib import Path

from .audit import audit
from .context import label_for, load_policy, plan_context, question_for
from .llm import LLM
from .models import AgentTurn, Session, TraceStep
from .safety import screen
from .tools import ROOT, Tools

SYSTEM_PROMPT_PATH = ROOT / "prompts" / "system_prompt.md"


_FILLER = {"i", "i'm", "im", "feel", "feeling", "felt", "am", "a", "bit", "little", "kind", "of", "sort", "really", "just",
           "so", "very", "pretty", "somewhat", "kinda", "sorta", "not", "quite", "right", "well", "great", "good"}
_VAGUE_CORE = {"off", "unwell", "weird", "odd", "strange", "bad", "sick", "wrong", "funny"}


def is_vague_symptom(value) -> bool:
    """True for answers like "feel off" that name no symptom. A vague value must not count as filled."""
    words = re.findall(r"[a-z']+", str(value).lower())
    return bool(words) and all(w in _FILLER | _VAGUE_CORE for w in words) and bool(set(words) & (_VAGUE_CORE | {"right", "well", "great", "good"}))


class HealthContextAgent:
    def __init__(self, llm: LLM, tools: Tools | None = None, max_questions: int = 2, policy: dict | None = None):
        self.llm = llm
        self.tools = tools or Tools()
        self.max_questions = max_questions
        self.policy = policy or load_policy()
        self.system_prompt = Path(SYSTEM_PROMPT_PATH).read_text()

    def respond(self, session: Session, message: str) -> AgentTurn:
        trace: list[TraceStep] = []
        session.history.append(("user", message))

        escalation = screen(message)
        if escalation:
            trace.append(TraceStep("safety_screen", {"escalated": escalation.category}))
            return self._finish(session, AgentTurn("escalate", escalation.text, trace))
        trace.append(TraceStep("safety_screen", {"escalated": None}))

        interp = self.llm.interpret(message, session.history, dict(session.known), session.pending_slot)
        intent = session.intent if (session.intent and interp.confidence < 0.6) else interp.intent
        session.intent = intent
        slots = dict(interp.slots)
        if "main_symptom" in slots and is_vague_symptom(slots["main_symptom"]):
            trace.append(TraceStep("vague_slot_ignored", {"slot": "main_symptom", "value": slots.pop("main_symptom")}))
        session.known.update(slots)
        pending = session.pending_slot
        if pending and pending not in session.known and len(message.split()) <= 12 and not (pending == "main_symptom" and is_vague_symptom(message)):
            session.known[pending] = message.strip()  # treat a short reply as the answer to our question
            trace.append(TraceStep("slot_from_reply", {"slot": pending}))
        session.pending_slot = None
        trace.append(TraceStep("interpret", {"intent": intent, "slots": dict(session.known)}))

        plan = plan_context(self.policy, intent, session.known, self.tools.profiles, session.user_id, session.consent)
        trace.append(TraceStep("plan_context", plan.summary()))

        askable = [s for s in plan.missing_critical if s not in session.asked_slots]
        if askable and len(session.asked_slots) < self.max_questions:
            slot = askable[0]
            session.asked_slots.append(slot)
            session.pending_slot = slot
            trace.append(TraceStep("ask", {"slot": slot, "budget_left": self.max_questions - len(session.asked_slots)}))
            question = question_for(self.policy, intent, slot)
            return self._finish(session, AgentTurn("clarify", question, trace, asked_slot=slot))

        snippets = self.tools.reference.search(intent, session.known)
        trace.append(TraceStep("ground", {"snippets": [s["id"] for s in snippets]}))
        assumptions = [label_for(self.policy, intent, s) for s in plan.missing_critical + plan.missing_helpful]
        bundle = {
            "intent": intent,
            "user_message": message,
            "resolved": plan.resolved,
            "assumptions": assumptions,
            "snippets": snippets,
        }
        draft = self.llm.draft(self.system_prompt, bundle)
        first_draft = draft
        issues = audit(draft, bundle)
        revised = False
        if issues:
            draft = self.llm.revise(draft, issues, bundle)
            revised = True
        final_issues = audit(draft, bundle)
        trace.append(TraceStep("audit", {"issues_first_pass": issues, "revised": revised, "issues_final": final_issues, "draft_before_revision": first_draft if revised else None}))
        turn = AgentTurn("answer", draft, trace, citations=[s["id"] for s in snippets])
        return self._finish(session, turn)

    @staticmethod
    def _finish(session: Session, turn: AgentTurn) -> AgentTurn:
        session.history.append(("agent", turn.text))
        return turn
