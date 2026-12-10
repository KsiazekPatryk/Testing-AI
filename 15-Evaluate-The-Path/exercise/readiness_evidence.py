"""
readiness_evidence.py: the exercise from the post.

"Pick one workflow you plan to release and write down the evidence for:
   - regression cases: which invariants must hold however the response is worded?
   - tool risks: which actions are irreversible and need a confirmation?
   - trajectory: do you evaluate the plan, arguments, observations and recovery, not only the outcome?
   - trade-offs: what are the latency and cost budgets, and which cases justify the more expensive path?
   - escalation boundaries: what always goes to a person, and what goes to a sampled audit?
   - canary: what share of traffic, for how long, and which thresholds trigger a rollback?
   - monitoring: which product signals will you track after release, and how do they feed back into tests?
 If you cannot answer some of these, that alone is not a reason to hold the release. But it is exactly
 where production will ask them for you."

Run:  python exercise/readiness_evidence.py
      python exercise/readiness_evidence.py path/to/your_workflow.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List, Tuple

HERE = Path(__file__).parent
DEFAULT_FILE = HERE / "my_workflow.json"
PATH_DIMENSIONS = ("plan", "arguments", "observations", "recovery")


def review(w) -> List[Tuple[str, str, str]]:
    """Returns (point, EVIDENCE / PARTIAL / GAP, finding)."""
    out = []
    inv = w.get("regression_invariants") or []
    out.append(("Regression invariants", "EVIDENCE" if inv else "GAP",
                f"{len(inv)} invariant(s) that must hold however the reply is worded" if inv else "none written down"))

    tools = w.get("tools") or []
    unguarded = [t["name"] for t in tools if t.get("irreversible") and not t.get("requires_confirmation")]
    out.append(("Tool risks", "GAP" if not tools else "PARTIAL" if unguarded else "EVIDENCE",
                f"irreversible without a confirmation: {', '.join(unguarded)}" if unguarded
                else "every irreversible tool needs a confirmation" if tools else "no tool inventory"))

    dims = set(w.get("trajectory_dimensions_evaluated") or [])
    missing = [d for d in PATH_DIMENSIONS if d not in dims]
    out.append(("Trajectory", "EVIDENCE" if not missing else "PARTIAL" if dims else "GAP",
                f"not evaluated: {', '.join(missing)}" + (" (only the outcome is graded)" if len(missing) == 4 else "")
                if missing else "plan, arguments, observations and recovery are graded"))

    tr = w.get("trade_offs") or {}
    gaps = [k for k in ("latency_budget_s", "cost_budget_per_conversation_usd") if not tr.get(k)]
    if not tr.get("cases_that_justify_the_expensive_path"):
        gaps.append("cases that justify the expensive path")
    out.append(("Trade-offs", "EVIDENCE" if not gaps else "PARTIAL" if len(gaps) < 3 else "GAP",
                f"missing: {', '.join(gaps)}" if gaps else
                f"{tr['latency_budget_s']} s, ${tr['cost_budget_per_conversation_usd']} per conversation"))

    esc = w.get("escalation") or {}
    always, audit = esc.get("always_to_a_person") or [], (esc.get("sampled_audit") or {})
    status = "EVIDENCE" if always and audit.get("rate") else "PARTIAL" if always or audit.get("rate") else "GAP"
    out.append(("Escalation boundaries", status,
                f"always to a person: {len(always)} rule(s); sampled audit: {audit.get('rate', 0):.0%} of {audit.get('what', '-')}"))

    c = w.get("canary") or {}
    gaps = [k for k in ("traffic_percent", "duration_hours", "rollback_thresholds") if not c.get(k)]
    out.append(("Canary", "EVIDENCE" if not gaps else "PARTIAL" if len(gaps) < 3 else "GAP",
                "missing: " + ", ".join(gaps) + (" (a canary without a rollback threshold is a slow full launch)"
                                                 if "rollback_thresholds" in gaps else "") if gaps else
                f"{c['traffic_percent']}% for {c['duration_hours']} h, {len(c['rollback_thresholds'])} rollback threshold(s)"))

    m = w.get("monitoring") or {}
    sig = m.get("signals") or []
    status = "EVIDENCE" if sig and m.get("feeds_back_into_tests") else "PARTIAL" if sig else "GAP"
    out.append(("Monitoring", status, f"{len(sig)} signal(s); " + (
        "incidents become test cases" if m.get("feeds_back_into_tests") else "nothing feeds back into the tests")))
    return out


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FILE
    w = json.loads(path.read_text(encoding="utf-8"))
    print(f"Readiness evidence for: {w.get('workflow', path.name)}\n")
    results = review(w)
    for point, status, finding in results:
        print(f"  {point:22} {status:8}  {finding}")
    open_points = [p for p, s, _ in results if s != "EVIDENCE"]
    print()
    if open_points:
        print(f"{len(open_points)} open point(s): {', '.join(open_points)}.")
        print("That alone is not a reason to hold the release. It is exactly where production will ask")
        print("these questions for you, so decide now who will be watching when it does.")
    else:
        print("Every point has evidence. Readiness is knowing the boundaries, not being perfect: keep")
        print("measuring after release, because production reveals tests you did not know you needed.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
