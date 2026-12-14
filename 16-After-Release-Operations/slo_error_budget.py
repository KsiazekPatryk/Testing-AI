"""
slo_error_budget.py: SLOs, error budgets and the events that fit in no budget.

Run:  python slo_error_budget.py

Observability becomes operational quality when it is tied to explicit targets and a practised
incident response. Three ideas from SRE work well here:

  SLI (indicator)  measured behaviour: p95 latency, share of grounded answers, cost per completed task
  SLO (objective)  a target for the indicator over a window: 99% of support conversations without a
                   wrong action on the account within 28 days
  error budget     how many failures the target allows: the 1% the team can "spend" on change

AI systems need several SLOs at once: latency, wrong answers, safety, tool reliability, cost. And
catastrophic events, such as an unauthorized refund to someone else's card, must not fit into any
budget. For them: zero tolerance.

  1. four SLOs over 28 days
  2. the budget that ran out: burn rate and alerts
  3. cost per completed task
  4. zero tolerance: the event a 99% target cannot see
"""

from __future__ import annotations

import sys
from pathlib import Path

from opskit import burn_rate, load_json, load_jsonl, mean

HERE = Path(__file__).parent


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def budget_status(rows, slo):
    bad = sum(r[slo["bad_field"]] for r in rows)
    total = sum(r[slo["total_field"]] for r in rows)
    allowed = (1 - slo["target"]) * total
    return bad, total, allowed


def main() -> None:
    cfg = load_json(HERE / "data" / "slo.json")
    rows = load_jsonl(HERE / "data" / "sli_daily.jsonl")

    header(f"1. FOUR SLOs OVER {cfg['window_days']} DAYS")
    print(f"  {'SLO':18} {'target':>7} {'achieved':>9} {'budget (events)':>16} {'spent':>7}  owner")
    for name, slo in cfg["slos"].items():
        bad, total, allowed = budget_status(rows, slo)
        achieved = 1 - bad / total
        spent = bad / allowed
        flag = "  <- budget exhausted" if spent > 1 else ""
        print(f"  {name:18} {slo['target']:7.1%} {achieved:9.2%} {allowed:16,.0f} {spent:7.0%}  {slo['owner']}{flag}")
        print(f"  {'':18} SLI: {slo['sli']}")
    print("\n  One number for 'quality' would hide which promise is broken. Four SLOs say it exactly.")

    header("2. THE BUDGET THAT RAN OUT: ACCOUNT ACTIONS")
    slo = cfg["slos"]["account_actions"]
    total_all = sum(r[slo["total_field"]] for r in rows)
    allowed = (1 - slo["target"]) * total_all
    fast, slow = cfg["alerts"]["fast_burn"], cfg["alerts"]["slow_burn"]
    spent, gone, first_fast, first_slow = 0, None, None, None
    print(f"  {'day':10} {'wrong actions':>13} {'burn rate':>10} {'7-day burn':>11} {'budget left':>12}")
    for i, r in enumerate(rows):
        spent += r["wrong_account_action"]
        br = burn_rate(r["wrong_account_action"], r["conversations"], slo["target"])
        week = rows[max(0, i - 6): i + 1]
        br7 = burn_rate(sum(x["wrong_account_action"] for x in week), sum(x["conversations"] for x in week), slo["target"])
        left = 1 - spent / allowed
        if br > fast["burn_rate_above"] and not first_fast:
            first_fast = r["day"]
        if br7 > slow["burn_rate_above"] and not first_slow:
            first_slow = r["day"]
        if left < 0 and not gone:
            gone = r["day"]
        if i % 3 == 0 or i >= 18:
            print(f"  {r['day']:10} {r['wrong_account_action']:13} {br:10.1f} {br7:11.1f} {left:12.0%}")
    print(f"\n  burn rate 1.0 = spending the budget exactly as fast as the SLO allows.")
    print(f"  fast-burn alert (1 day above {fast['burn_rate_above']}): first on {first_fast}")
    print(f"  slow-burn alert (7 days above {slow['burn_rate_above']}): first on {first_slow}")
    print(f"  budget gone on: {gone or 'not within the window'}")
    before = mean([r["wrong_account_action"] for r in rows[:19]])
    after = mean([r["wrong_account_action"] for r in rows[19:]])
    print(f"\n  A prompt change on {rows[19]['day']} took wrong account actions from ~{before:.0f} to ~{after:.0f} a day.")
    print("  The fast-burn alert fired the same day. A budget meant to last 28 days was gone "
          f"{(rows.index(next(r for r in rows if r['day'] == gone)) - 19) if gone else '-'} days later.")
    print("  When the budget is gone, the team stops spending it: no more risky changes until the SLO")
    print("  recovers, and the time goes into reliability instead.")

    header("3. COST PER COMPLETED TASK")
    budget = cfg["cost"]["budget_usd"]
    per_day = [r["cost_usd"] / r["completed_tasks"] for r in rows]
    over = sum(c > budget for c in per_day)
    total = sum(r["cost_usd"] for r in rows) / sum(r["completed_tasks"] for r in rows)
    print(f"  budget ${budget:.3f}; 28-day average ${total:.4f}; days over budget: {over} of {len(rows)};"
          f" worst day ${max(per_day):.4f}")
    print("  Cost is an SLO too: a fix that doubles the model calls can pass every quality check.")

    header("4. ZERO TOLERANCE")
    events = [(r["day"], e) for r in rows for e in r["catastrophic"]]
    print("  Never in any budget:")
    for z in cfg["zero_tolerance"]:
        print(f"    - {z}")
    print("\n  This window:")
    for day, e in events:
        print(f"    {day}  {e}")
    slo = cfg["slos"]["account_actions"]
    bad, total, allowed = budget_status(rows, slo)
    print(f"\n  In the account-actions SLO this event is 1 of {total:,} conversations ({1 / total:.4%}) and")
    print(f"  1 of {allowed:,.0f} allowed failures. A 99% target cannot see it. Each such event is an")
    print("  incident on its own: it opens incident_response.py, whatever the budget says.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
