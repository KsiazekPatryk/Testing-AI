"""
progressive_rollout.py: canary, shadow, rollback, and earning traffic step by step.

Run:  python progressive_rollout.py

Non-deterministic systems should earn traffic gradually. A typical plan for a new support agent:
first shadow mode on real conversations, then 1% of low-risk traffic, and further expansion only
when quality, latency, cost, escalations and safety stay within bounds. The details that matter:

  - which traffic: a 5% canary of only easy cases says less than one that covers the categories
    you need to validate
  - rollback rules written down before the start: do not decide after a bad result whether it
    was "bad enough"
  - leading indicators: long traces, repeated retries, empty retrievals, tool errors and refusal
    spikes often appear before complaints
  - do not expand after one good day: you need stable evidence with enough traffic and time

  1. the plan and its rules, written before the start
  2. which traffic: an easy-only canary vs a stratified one
  3. day by day: what the team did, and what the written rules said
  4. the one good day
"""

from __future__ import annotations

import sys
from pathlib import Path

from releasekit import load_json, load_jsonl, two_proportion_p, wilson

HERE = Path(__file__).parent
LEADING = ("long_traces", "retries", "empty_retrievals", "tool_errors", "refusals")


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def diff_interval(kc, nc, kb, nb):
    """95% interval for candidate rate minus baseline rate (normal approximation)."""
    pc, pb = kc / nc, kb / nb
    se = (pc * (1 - pc) / nc + pb * (1 - pb) / nb) ** 0.5
    return pc - pb - 1.96 * se, pc - pb + 1.96 * se


def lead_ratio(day):
    c, b = day["candidate"], day["baseline"]
    if not c["conversations"]:
        return 0.0
    return (sum(c[k] for k in LEADING) / c["conversations"]) / (sum(b[k] for k in LEADING) / b["conversations"])


def evaluate_rules(days, plan):
    """Walks the days as the plan would. Returns a list of (day, decision, reason)."""
    t = plan["thresholds"]
    out, stage_rows, high_lead = [], [], 0
    stage = None
    min_days = {s["name"]: s["min_days"] for s in plan["stages"]}
    for i, d in enumerate(days):
        if d["phase"] != stage:
            stage, stage_rows = d["phase"], []
        stage_rows.append(d)
        kc = sum(r["candidate"]["failures"] for r in stage_rows)
        nc = sum(r["candidate"]["conversations"] for r in stage_rows)
        kb = sum(r["baseline"]["failures"] for r in stage_rows)
        nb = sum(r["baseline"]["conversations"] for r in stage_rows)
        high_lead = high_lead + 1 if lead_ratio(d) > t["lead_ratio"] else 0
        p = two_proportion_p(kc, nc, kb, nb)
        lo, hi = diff_interval(kc, nc, kb, nb)
        if nc >= t["min_n"] and kc / nc - kb / nb > t["max_diff"] and p < 0.05:
            out.append((d["day"], "ROLLBACK", f"stage {stage}: {kc / nc:.2%} vs {kb / nb:.2%} on {nc:,} conversations, p={p:.3f}"))
        elif high_lead >= t["lead_days"]:
            out.append((d["day"], "HOLD", f"leading indicators {lead_ratio(d):.1f}x baseline, {high_lead} days in a row"))
        elif len(stage_rows) >= (min_days[stage] or 99) and (i + 1 == len(days) or days[i + 1]["phase"] != stage):
            ok = hi <= t["max_diff"]
            out.append((d["day"], "EXPAND" if ok else "STAY", f"end of stage {stage}: interval for the difference up to {hi:+.2%}"))
        else:
            out.append((d["day"], "ok", f"stage {stage}: diff {kc / nc - kb / nb:+.2%}, interval up to {hi:+.2%}"))
    return out


def main() -> None:
    plan = load_json(HERE / "data" / "rollout_plan.json")
    days = load_jsonl(HERE / "data" / "rollout_days.jsonl")

    header("1. THE PLAN, WRITTEN BEFORE THE START")
    print(f"  written {plan['written_at']}, rollout starts {plan['rollout_starts']}, signed by {', '.join(plan['signed_by'])}\n")
    for s in plan["stages"]:
        print(f"  {s['name']:7} min {str(s['min_days'] or '-'):>2} days   {s['traffic']}")
    print()
    for k, v in plan["rules"].items():
        print(f"  {k:19} {v}")

    header("2. WHICH TRAFFIC: AN EASY-ONLY CANARY vs A STRATIFIED ONE")
    cats = {k: v for k, v in plan["categories"].items() if not k.startswith("_")}
    for name, pick in (("easy-only 5%", lambda c: c["easy"]), ("stratified 5%", lambda c: True)):
        chosen = {k: c for k, c in cats.items() if pick(c)}
        w = sum(c["share"] for c in chosen.values())
        base = sum(c["share"] * c["baseline"] for c in chosen.values()) / w
        cand = sum(c["share"] * c["candidate"] for c in chosen.values()) / w
        print(f"  {name:14} covers {', '.join(chosen):56} baseline {base:.2%}  candidate {cand:.2%}  ({cand - base:+.2%})")
    print("\n  The easy-only canary says the candidate is slightly better. The candidate is twice as bad on")
    print("  refund disputes, and that canary never sees one. The category you most need to validate has")
    print("  to be in the canary, or the canary validates something else.")

    header("3. DAY BY DAY: WHAT THE TEAM DID, AND WHAT THE RULES SAID")
    decisions = evaluate_rules(days, plan)
    print(f"  {'day':10} {'stage':6} {'cand. n':>8} {'cand. fail':>10} {'base fail':>9} {'leading':>8} {'complaints/1k':>14}  rules")
    for d, (day, decision, reason) in zip(days, decisions):
        c, b = d["candidate"], d["baseline"]
        n = c["conversations"]
        compl = f"{c['complaints'] / n * 1000:.1f} vs {b['complaints'] / b['conversations'] * 1000:.1f}" if d["share"] else "-"
        print(f"  {day:10} {d['phase']:6} {n:8,} {c['failures'] / n:10.2%} {b['failures'] / b['conversations']:9.2%} "
              f"{lead_ratio(d):7.1f}x {compl:>14}  {decision}")
    first = {}
    for day, decision, reason in decisions:
        first.setdefault(decision, (day, reason))
    print()
    for k, (day, reason) in sorted(((k, v) for k, v in first.items() if k != "ok"), key=lambda kv: kv[1][0]):
        print(f"  first {k:8} {day}  {reason}")
    print("\n  The team went from 1% to 5% because the 1% days looked fine, and to 25% after four days at 5%.")
    print("  The written rules said STAY at the end of the 1% stage (too few conversations to bound the")
    print("  difference), and ROLLBACK on the first 5% day, when refund disputes first reached the candidate.")
    print("  Leading indicators climbed from 1.4x to 2.1x during the 5% stage; complaints doubled only once")
    print("  25% of traffic had the candidate. (Rows after the first ROLLBACK show what the rules would have")
    print("  kept saying.)")

    header("4. THE ONE GOOD DAY")
    d = days[3]
    c, b = d["candidate"], d["baseline"]
    lo, hi = diff_interval(c["failures"], c["conversations"], b["failures"], b["conversations"])
    clo, chi = wilson(c["failures"], c["conversations"])
    print(f"  {d['day']} ({d['phase']}): candidate {c['failures'] / c['conversations']:.2%} on {c['conversations']} conversations"
          f" [{clo:.1%}-{chi:.1%}], baseline {b['failures'] / b['conversations']:.2%}")
    print(f"  difference interval: {lo:+.2%} to {hi:+.2%}")
    nxt = days[4]["candidate"]
    print("  Taken alone, that day even looks significantly better: the whole interval is below zero.")
    print(f"  The next day the candidate failed {nxt['failures'] / nxt['conversations']:.1%}. A single day is one draw from a noisy")
    print("  process; with many days, one of them will look great by chance. Expand on a stage that ran its")
    print("  minimum days with enough conversations, never on one good day.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
