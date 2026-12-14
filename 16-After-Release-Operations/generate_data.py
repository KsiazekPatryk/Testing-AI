"""
generate_data.py: writes the generated example data in data/ (always the same content).

Run:  python generate_data.py

  actions.jsonl   one week of actions by a support agent (refunds, e-mails, address changes), each
                  with the intent, the command, the tool's response, the real state read back from
                  the target system, and whether the customer came back within 7 days
  counters.jsonl  28 days of simple product counters for an AI assistant; a new version ships on day 15
  sli_daily.jsonl 28 days of good/bad events per SLI (latency, grounded answers, wrong account
                  actions, tool reliability) plus cost per completed task and catastrophic events
The refund traces, the signal owners, the SLO definitions, the incident and the exercise are
hand-written JSON files.
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"
START = date(2026, 11, 16)
RELEASE_DAY = 15            # 2026-11-30


def actions(rng: random.Random):
    # tool: (share, P(tool says ok), real states when ok with probabilities)
    spec = {
        "issue_refund": (0.40, 0.994, [("settled", 0.962), ("declined_by_provider", 0.024), ("pending_over_48h", 0.014)]),
        "send_email": (0.35, 0.998, [("delivered", 0.972), ("bounced", 0.022), ("spam_folder", 0.006)]),
        "update_address": (0.25, 0.999, [("updated", 0.979), ("not_found_on_read_back", 0.015), ("truncated", 0.006)]),
    }
    good = {"settled", "delivered", "updated"}
    rows = []
    for i in range(2400):
        tool = rng.choices(list(spec), [v[0] for v in spec.values()])[0]
        _, p_ok, states = spec[tool]
        ok = rng.random() < p_ok
        if ok:
            state = rng.choices([s for s, _ in states], [p for _, p in states])[0]
        else:
            state = "no_change"
        came_back = rng.random() < (0.06 if state in good else 0.55)
        rows.append({"id": f"act-{i + 1:04d}", "day": str(START + timedelta(days=21 + i % 7)), "tool": tool,
                     "intent": {"issue_refund": "return the customer's money",
                                "send_email": "send the customer the confirmation",
                                "update_address": "change the delivery address"}[tool],
                     "command": tool, "tool_response": "ok" if ok else "error",
                     "actual_state": state, "verified_by": {"issue_refund": "payment provider event",
                                                            "send_email": "mail delivery webhook",
                                                            "update_address": "read-back from the orders database"}[tool],
                     "customer_came_back_7d": came_back})
    return rows


def counters(rng: random.Random):
    base = {"regenerations": 0.031, "undo_or_cancel": 0.012, "repeated_prompts": 0.044,
            "escalations": 0.051, "abandoned_flows": 0.083, "same_question_twice": 0.022}
    lift = {"regenerations": 1.45, "repeated_prompts": 1.35, "same_question_twice": 1.85,
            "abandoned_flows": 1.18}
    rows = []
    for d in range(28):
        n = int(rng.gauss(4000, 150))
        after = d + 1 >= RELEASE_DAY
        row = {"day": str(START + timedelta(days=d)), "conversations": n,
               "http_5xx_rate": round(max(0, rng.gauss(0.002, 0.0004)), 4),
               "avg_turns": round(rng.gauss(4.1 * (1.12 if after else 1), 0.08), 2)}
        for k, r in base.items():
            rate = r * (lift.get(k, 1.0) if after else 1.0)
            row[k] = max(0, int(rng.gauss(n * rate, (n * rate) ** 0.5)))
        rows.append(row)
    return rows


def sli_daily(rng: random.Random):
    rows = []
    for d in range(28):
        n = int(rng.gauss(4000, 150))
        changed = d + 1 >= 20                                  # a prompt change on day 20 hurts account actions
        bad_actions = int(rng.gauss(n * (0.03 if changed else 0.004), 4))
        rows.append({"day": str(START + timedelta(days=d)), "conversations": n,
                     "slow_over_4s": max(0, int(rng.gauss(n * 0.007, 6))),
                     "ungrounded": max(0, int(rng.gauss(n * 0.022, 8))),
                     "wrong_account_action": max(0, bad_actions),
                     "tool_calls": n * 3, "tool_failures": max(0, int(rng.gauss(n * 3 * 0.003, 5))),
                     "completed_tasks": int(n * 0.81), "cost_usd": round(n * 0.81 * rng.gauss(0.036, 0.002), 2),
                     "catastrophic": (["unauthorized refund to a card that is not the customer's (RF-60417)"]
                                      if d + 1 == 22 else [])})
    return rows


def write_jsonl(name, rows):
    with open(DATA / name, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def main() -> None:
    DATA.mkdir(exist_ok=True)
    write_jsonl("actions.jsonl", actions(random.Random(16)))
    write_jsonl("counters.jsonl", counters(random.Random(16)))
    write_jsonl("sli_daily.jsonl", sli_daily(random.Random(16)))
    print(f"Wrote example data to {DATA}")


if __name__ == "__main__":
    main()
