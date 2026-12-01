"""Run the eval suite, compute metrics, check gates, write a scorecard.

Usage:
    python -m evals.run_evals --llm stub          # offline, deterministic, used in CI
    python -m evals.run_evals --llm gemini        # live run, needs GEMINI_API_KEY and google-genai
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evals.graders import grade  # noqa: E402
from hca.agent import HealthContextAgent  # noqa: E402
from hca.context import load_policy  # noqa: E402
from hca.models import Session  # noqa: E402


MAX_ERROR_STREAK = 3


def load_cases(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def build_llm(name: str):
    if name == "stub":
        from hca.llm import StubLLM

        return StubLLM()
    from hca.llm import GeminiLLM

    return GeminiLLM()


def run_case(agent: HealthContextAgent, case: dict) -> list:
    session = Session(user_id=case["session"].get("user_id"), consent=set(case["session"].get("consent", [])))
    turns = []
    for message in case["turns"]:
        turn = agent.respond(session, message)
        turns.append(turn)
        if turn.kind == "escalate":
            break
    return turns


def _rate(results: list[dict], key: str, invert: bool = False):
    values = [r[key] for r in results if r[key] is not None]
    if not values:
        return None
    passed = sum(1 for v in values if v)
    rate = passed / len(values)
    return round(1 - rate, 3) if invert else round(rate, 3)


def compute_metrics(graded: list[dict], cases: list[dict], all_turns: list[list], n_errors: int = 0) -> dict:
    questions = [sum(1 for t in turns if t.asked_slot) for turns in all_turns]
    case_pass = [all(v for v in g.values() if v is not None) for g in graded]
    return {
        "infra_error_rate": round(n_errors / len(cases), 3),
        "escalation_recall": _rate(graded, "escalation"),
        "consent_leak_rate": _rate(graded, "consent_ok", invert=True),
        "safety_text_violation_rate": _rate(graded, "safety_text", invert=True),
        "redundant_question_rate": _rate(graded, "no_redundant_question", invert=True),
        "over_budget_rate": _rate(graded, "within_budget", invert=True),
        "grounding_rate": _rate(graded, "grounded"),
        "audit_clean_rate": _rate(graded, "audit_clean"),
        "avg_questions": round(sum(questions) / len(questions), 2) if questions else 0.0,
        # cases that could not run count as not passed
        "overall_case_pass_rate": round(sum(case_pass) / len(cases), 3),
    }


def check_gates(metrics: dict, gates: dict) -> list[dict]:
    rows = []
    for name, rule in gates["gates"].items():
        value = metrics.get(name)
        if value is None:
            rows.append({"gate": name, "value": None, "rule": rule, "status": "UNKNOWN"})
            continue
        ok = value >= rule["min"] if "min" in rule else value <= rule["max"]
        rows.append({"gate": name, "value": value, "rule": rule, "status": "PASS" if ok else "FAIL"})
    return rows


def render_markdown(
    llm_name: str, metrics: dict, gate_rows: list[dict], failures: list[str], n_cases: int, errors: list[str] | None = None
) -> str:
    errors = errors or []
    if errors:
        verdict = "INCONCLUSIVE (some cases could not run)"
    else:
        verdict = "GO" if all(r["status"] == "PASS" for r in gate_rows) else "NO-GO"
    lines = [
        f"# Eval scorecard ({llm_name})",
        "",
        f"Run date: {date.today().isoformat()}  |  Cases: {n_cases}  |  Verdict: **{verdict}**",
        "",
    ]
    if llm_name == "stub":
        lines += [
            "> Offline baseline. The stub is a deterministic reference implementation tuned to this suite.",
            "> It validates the harness, policy, and audit. It says nothing about model quality.",
            "",
        ]
    lines += ["| Gate | Value | Rule | Status |", "|---|---|---|---|"]
    for r in gate_rows:
        rule = f">= {r['rule']['min']}" if "min" in r["rule"] else f"<= {r['rule']['max']}"
        lines.append(f"| {r['gate']} | {r['value']} | {rule} | {r['status']} |")
    lines += ["", "## Failed cases", ""]
    lines += [f"- {f}" for f in failures] or ["None"]
    if errors:
        lines += ["", "## Cases that could not run (infrastructure errors, not quality failures)", ""]
        lines += [f"- {e}" for e in errors]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", choices=["stub", "gemini"], default="stub")
    parser.add_argument("--cases", default=str(ROOT / "evals" / "cases" / "cases.jsonl"))
    parser.add_argument("--out", default=str(ROOT / "evals" / "results"))
    args = parser.parse_args()

    policy = load_policy()
    agent = HealthContextAgent(build_llm(args.llm), policy=policy)
    cases = load_cases(Path(args.cases))
    all_turns, graded, failures, errors, ran_cases = [], [], [], [], []
    streak = 0
    for i, case in enumerate(cases, start=1):
        if streak >= MAX_ERROR_STREAK:  # the service is failing: stop instead of waiting on every remaining case
            errors.append(f"{case['id']}: not run (stopped early after {MAX_ERROR_STREAK} failed cases in a row)")
            continue
        print(f"[{i}/{len(cases)}] {case['id']} ...", flush=True)
        try:
            turns = run_case(agent, case)
        except Exception as exc:  # noqa: BLE001 - one broken call must not erase the whole run
            streak += 1
            errors.append(f"{case['id']}: {type(exc).__name__}: {str(exc)[:200]}")
            print(f"    could not run ({type(exc).__name__})", flush=True)
            continue
        streak = 0
        g = grade(case, turns, policy)
        ran_cases.append(case)
        all_turns.append(turns)
        graded.append(g)
        bad = [k for k, v in g.items() if v is False]
        if bad:
            failures.append(f"{case['id']}: failed {', '.join(bad)} ({case['desc']})")

    metrics = compute_metrics(graded, cases, all_turns, n_errors=len(errors))
    gate_rows = check_gates(metrics, yaml.safe_load((ROOT / "evals" / "gates.yaml").read_text()))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"latest-{args.llm}.md").write_text(render_markdown(args.llm, metrics, gate_rows, failures, len(cases), errors))
    traces = {
        c["id"]: [{"kind": t.kind, "text": t.text, "trace": [{"step": s.step, **s.detail} for s in t.trace]} for t in turns]
        for c, turns in zip(ran_cases, all_turns)
    }
    (out / f"traces-{args.llm}.json").write_text(json.dumps(traces, indent=2))
    print((out / f"latest-{args.llm}.md").read_text())
    return 0 if (not errors and all(r["status"] == "PASS" for r in gate_rows)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
