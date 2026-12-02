"""Chat with the agent in your terminal and watch its decisions.

Usage:
    python demo.py                                  # offline stub, no key needed
    python demo.py --user p_alex --consent basic_profile
    python demo.py --llm gemini                     # live, needs GEMINI_API_KEY and GEMINI_MODEL

Type a health question. After each reply you see the trace: what the agent resolved,
what it asked, and why. Type 'quit' to stop.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from hca.agent import HealthContextAgent  # noqa: E402
from hca.models import Session  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Chat with the health context agent.")
    parser.add_argument("--llm", choices=["stub", "gemini"], default="stub")
    parser.add_argument("--user", default=None, help="fictional profile: p_alex, p_sam or p_lee")
    parser.add_argument("--consent", default="", help="comma-separated scopes: basic_profile, lab_history, wearable, medications")
    args = parser.parse_args()

    if args.llm == "gemini":
        from hca.llm import GeminiLLM

        llm = GeminiLLM()
    else:
        from hca.llm import StubLLM

        llm = StubLLM()

    consent = {s.strip() for s in args.consent.split(",") if s.strip()}
    session = Session(user_id=args.user, consent=consent)
    agent = HealthContextAgent(llm)

    print(f"Model: {args.llm} | profile: {args.user or 'none'} | consent: {sorted(consent) or 'none'}")
    print("Fictional data only. Not medical advice. Type 'quit' to stop.\n")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if message.lower() in {"quit", "exit"}:
            return 0
        if not message:
            continue
        turn = agent.respond(session, message)
        print(f"\nAgent ({turn.kind}): {turn.text}\n")
        print("  How it decided:")
        for step in turn.trace:
            detail = ", ".join(f"{k}={v}" for k, v in step.detail.items())
            print(f"    - {step.step}: {detail}")
        print()


if __name__ == "__main__":
    raise SystemExit(main())
