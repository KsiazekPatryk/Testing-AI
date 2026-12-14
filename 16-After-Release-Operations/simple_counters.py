"""
simple_counters.py: sometimes a simple counter is enough.

Run:  python simple_counters.py

You do not always need a big platform. Imagine that after a new browser version ships, clicks on the
"back" button suddenly go up. The browser works, nothing crashes. But users click "back", nothing
happens, so they click again. The symptom is far from the cause, but it says the product is sick
before anyone has a reproducible bug.

In AI systems such counters are: regenerated answers, undo and cancel, repeated prompts, longer
conversations, the escalation rate, abandoned flows, users asking the same question twice. None of
them proves a bad answer on its own. But they show where reality pushes back.

And somebody has to watch the monitors. Logs do not fix production. Observability only makes sense
when signals have an owner with curiosity and the authority to act.

  1. 28 days of counters, a new version on day 15
  2. one counter, day by day
  3. who was watching
"""

from __future__ import annotations

import sys
from pathlib import Path

from opskit import baseline_shift, load_json, load_jsonl, mean

HERE = Path(__file__).parent
RELEASE_DAY = 15
COUNTERS = ["regenerations", "undo_or_cancel", "repeated_prompts", "avg_turns", "escalations",
            "abandoned_flows", "same_question_twice", "http_5xx_rate"]


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def rate(row, name):
    return row[name] if name in ("avg_turns", "http_5xx_rate") else row[name] / row["conversations"]


def fmt(name, v):
    return f"{v:.2f}" if name == "avg_turns" else f"{v:.2%}"


def shifts(rows):
    before, after = rows[:RELEASE_DAY - 1], rows[RELEASE_DAY - 1:]
    out = {}
    for c in COUNTERS:
        hist = [rate(r, c) for r in before]
        out[c] = {"before": mean(hist), "after": mean([rate(r, c) for r in after]),
                  "first_day_sd": baseline_shift(hist, rate(after[0], c)),
                  "first_alert_day": next((r["day"] for r in after if baseline_shift(hist, rate(r, c)) > 3), None)}
    return out


def main() -> None:
    rows = load_jsonl(HERE / "data" / "counters.jsonl")
    owners = load_json(HERE / "data" / "signal_owners.json")
    s = shifts(rows)

    header("1. 28 DAYS OF COUNTERS, A NEW VERSION ON DAY 15")
    print(f"  ~4,000 conversations a day. Release on {rows[RELEASE_DAY - 1]['day']}. Per conversation:\n")
    print(f"  {'counter':20} {'14 days before':>15} {'14 days after':>14} {'change':>8} {'day 1 after':>12}")
    for c in COUNTERS:
        x = s[c]
        change = x["after"] / x["before"] - 1
        flag = "  <- moved" if x["first_alert_day"] else ""
        print(f"  {c:20} {fmt(c, x['before']):>15} {fmt(c, x['after']):>14} {change:+8.0%} "
              f"{x['first_day_sd']:+9.1f} sd{flag}")
    print("\n  The error rate did not move: the assistant works, nothing crashes. But people regenerate")
    print("  answers, repeat themselves and ask the same question twice. Like the back button, the")
    print("  symptom is far from the cause. It says where to look before anyone has a bug report.")

    header("2. ONE COUNTER, DAY BY DAY: SAME QUESTION TWICE")
    top = max(rate(r, "same_question_twice") for r in rows)
    for i, r in enumerate(rows):
        v = rate(r, "same_question_twice")
        mark = "  <- release" if i + 1 == RELEASE_DAY else ""
        print(f"  {r['day']}  {v:5.2%}  {'#' * int(round(v / top * 40))}{mark}")
    print("  A counter this simple needs no platform: one log line per conversation and a GROUP BY.")

    header("3. WHO WAS WATCHING")
    print(f"  Alerts go to {owners['alert_channel']}. For every counter that moved:\n")
    for c in COUNTERS:
        x, o = s[c], owners["signals"][c]
        if not x["first_alert_day"]:
            continue
        owner = o["owner"] or "NOBODY"
        runbook = o["runbook"] or "none"
        print(f"  {c:20} alert from {x['first_alert_day']}   owner: {owner:24} runbook: {runbook}")
    unowned = [c for c in COUNTERS if s[c]["first_alert_day"] and not owners["signals"][c]["owner"]]
    print(f"\n  {len(unowned)} of the moved counters have no owner: {', '.join(unowned)}.")
    print("  Their alerts went to a channel of 412 people, and each of them assumed someone else had it.")
    print("  Give every signal a person with the curiosity to look and the authority to act, and a")
    print("  runbook that says what 'act' means.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
