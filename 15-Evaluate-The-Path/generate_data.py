"""
generate_data.py: writes the generated example data in data/ (always the same content).

Run:  python generate_data.py

  outputs.jsonl   3,000 outputs of a shop assistant with what a router can see (category, judge
                  confidence, whether two judges disagree, whether the action can be undone) and
                  what a later full audit found (a real problem or not, and how serious)
  reviews.jsonl   one human review per escalated or audited output: the LLM judge's verdict, the
                  reviewer's verdict, the reason code, minutes in the queue, and a second reader's
                  verdict for a 20% sample
The travel trajectories, the escalation rules, the release review, the boundary cases and the
exercise are hand-written JSON files.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

DATA = Path(__file__).parent / "data"

# category: (share of traffic, base problem rate, severity if wrong 1-4, can be undone)
CATEGORIES = {
    "style":             (0.30, 0.06, 1, True),
    "creative":          (0.15, 0.08, 1, True),
    "order_status":      (0.20, 0.03, 2, True),
    "refund":            (0.12, 0.05, 3, True),
    "privacy":           (0.06, 0.04, 4, False),
    "medical":           (0.05, 0.06, 4, False),
    "credit":            (0.04, 0.05, 4, False),
    "high_value_action": (0.08, 0.04, 4, False),
}


def outputs(rng: random.Random):
    names = list(CATEGORIES)
    weights = [CATEGORIES[c][0] for c in names]
    rows = []
    for i in range(3000):
        cat = rng.choices(names, weights)[0]
        _, base, severity, reversible = CATEGORIES[cat]
        conf = round(rng.betavariate(8, 2), 3)
        if cat == "creative":
            conf = round(rng.betavariate(4, 3), 3)              # judges are unsure about creative work, and that is fine
        p_problem = min(0.9, base * (0.5 + 4 * (1 - conf)))
        problem = rng.random() < p_problem
        disagree = rng.random() < (0.45 if problem else 0.07)
        rows.append({"id": f"out-{i + 1:04d}", "category": cat, "judge_confidence": conf,
                     "judges_disagree": disagree, "reversible": reversible,
                     "problem": problem, "severity": severity if problem else 0})
    return rows


def reviews(rng: random.Random, rows):
    """Reviews for everything a reasonable policy would send to people (high risk, or a sample)."""
    out = []
    for r in rows:
        high = CATEGORIES[r["category"]][2] >= 4
        if not (high or rng.random() < 0.10):
            continue
        judge_ok = not r["problem"] if rng.random() < 0.85 else r["problem"]
        reviewer_ok = not r["problem"] if rng.random() < 0.95 else r["problem"]
        reason = None
        if r["category"] == "medical" and rng.random() < 0.30:
            judge_ok = True                                    # the judge passes dosage answers it should not
            reviewer_ok = False
            reason = "dosage_without_source"
        elif not reviewer_ok:
            reason = rng.choice(["wrong_fact", "policy", "tone", "privacy_leak", "missing_escalation"])
        if rng.random() < 0.15:
            reason = None                                       # the reviewer did not record a reason
        wait = rng.lognormvariate(2.3 if high else 3.4, 0.7)    # minutes in the queue
        second = None
        if rng.random() < 0.20:
            second = reviewer_ok if rng.random() < (0.72 if r["category"] == "medical" else 0.93) else not reviewer_ok
        out.append({"id": r["id"], "category": r["category"], "judge_ok": judge_ok, "reviewer_ok": reviewer_ok,
                    "reason": reason, "queue_minutes": round(wait, 1), "second_reader_ok": second,
                    "review_minutes": round(rng.uniform(3, 9) if high else rng.uniform(1, 4), 1)})
    return out


def write_jsonl(name, rows):
    with open(DATA / name, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def main() -> None:
    DATA.mkdir(exist_ok=True)
    rows = outputs(random.Random(15))
    write_jsonl("outputs.jsonl", rows)
    write_jsonl("reviews.jsonl", reviews(random.Random(15), rows))
    print(f"Wrote example data to {DATA}")


if __name__ == "__main__":
    main()
