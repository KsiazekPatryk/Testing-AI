"""
command_vs_state.py: a dashboard can tell the truth about the wrong thing.

Run:  python command_vs_state.py

During the Three Mile Island accident in 1979, operators saw an indicator showing that a valve had
been signalled to close. The valve was in fact still open. The system showed the state of the
command, not the physical state.

In AI systems the lesson is very current. "Tool called" or "search finished" only proves that the
agent tried to do something. It does not prove the effect. Traces should keep apart: the intent,
the command, the tool's response, the actual state, and the impact. Record the state before and
after the action, and when you can, check the effect independently: a second tool, a read-back,
an event from the target system.

  1. two dashboards over the same week of actions
  2. what the gap is made of
  3. impact: customers who had to come back
  4. one action, written as a fluent trace and as five separate fields
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

from opskit import load_jsonl, mean

HERE = Path(__file__).parent
GOOD = {"settled", "delivered", "updated"}


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def main() -> None:
    acts = load_jsonl(HERE / "data" / "actions.jsonl")
    by_tool = defaultdict(list)
    for a in acts:
        by_tool[a["tool"]].append(a)

    header("1. TWO DASHBOARDS, THE SAME WEEK")
    print(f"  {len(acts):,} actions by the support agent.\n")
    print(f"  {'tool':16} {'dashboard A: tool said ok':>26} {'dashboard B: effect verified':>29}   verified by")
    for tool, rs in by_tool.items():
        a = mean([r["tool_response"] == "ok" for r in rs])
        b = mean([r["actual_state"] in GOOD for r in rs])
        print(f"  {tool:16} {a:26.1%} {b:29.1%}   {rs[0]['verified_by']}")
    a_all = mean([r["tool_response"] == "ok" for r in acts])
    b_all = mean([r["actual_state"] in GOOD for r in acts])
    print(f"  {'all':16} {a_all:26.1%} {b_all:29.1%}")
    print("\n  Dashboard A is not lying. It reports the command, exactly like the valve indicator did.")

    header("2. WHAT THE GAP IS MADE OF")
    gap = [r for r in acts if r["tool_response"] == "ok" and r["actual_state"] not in GOOD]
    print(f"  {len(gap)} actions where the tool said 'ok' and the effect did not happen as intended:")
    for (tool, state), k in Counter((r["tool"], r["actual_state"]) for r in gap).most_common():
        print(f"    {k:4}  {tool:16} {state}")
    print("  None of these is an error in the agent's log. All of them are errors for the customer.")

    header("3. IMPACT: CUSTOMERS WHO CAME BACK WITHIN 7 DAYS")
    ok_effect = [r for r in acts if r["actual_state"] in GOOD]
    print(f"  effect verified:                       {mean([r['customer_came_back_7d'] for r in ok_effect]):5.0%}")
    print(f"  tool said ok, effect did not happen:   {mean([r['customer_came_back_7d'] for r in gap]):5.0%}")
    print("  The impact is the fifth field. It is usually the last one anyone measures.")

    header("4. ONE ACTION, TWO WAYS TO WRITE IT DOWN")
    r = next(x for x in gap if x["tool"] == "issue_refund" and x["customer_came_back_7d"])
    print("  A fluent trace (what the agent believed):")
    print(f"    [{r['id']}] issue_refund called -> ok. Refund completed. Customer informed: 'Your money is on its way.'")
    print("\n  The same action as five fields, with the state before and after:")
    print(f"    intent          {r['intent']}")
    print(f"    command         {r['command']}(order, amount)")
    print(f"    tool response   {r['tool_response']}")
    print(f"    actual state    before: not refunded  ->  after: {r['actual_state']}   ({r['verified_by']})")
    print(f"    impact          customer came back within 7 days: {'yes' if r['customer_came_back_7d'] else 'no'}")
    print("\n  A fluent trace can be fiction when it records what the agent considered done, not what")
    print("  actually happened.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
