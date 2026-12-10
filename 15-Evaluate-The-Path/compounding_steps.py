"""
compounding_steps.py: the math is unforgiving.

Run:  python compounding_steps.py

An agent that acts chooses steps, calls tools, interprets results and causes side effects. Quality
covers every step, not just the final message. If each step succeeds 99% of the time, the workflow
does not succeed 99% of the time: errors compound across dependent steps.

  1. the table from the post: 99% per step over 5, 10, 20 and 50 steps
  2. turned around: the per-step reliability a long workflow needs
  3. what the table leaves out: a travel agent (search, confirm, book, email) with silent errors,
     stale context and tool failures, where every step reports "ok" more often than the trip is right
"""

from __future__ import annotations

import random
import sys
from collections import Counter

from agentkit import chain_success, per_step_needed

RUNS = 10_000
# What can go wrong in the travel workflow, per run (simulated rates)
MISREAD_DATE = 0.02        # the agent reads "next Friday" as the wrong date: nothing fails, it just searches the wrong day
SEARCH_ERROR = 0.01        # the flight search returns an error (visible)
RETRY_WORKS = 0.80         # a retry after a search error succeeds
PRICE_CHANGED = 0.03       # the fare changed between search and booking (stale context)
RECHECKS_PRICE = 0.50      # how often this agent re-reads the fare before booking
BOOKING_ERROR = 0.01       # the booking tool fails (visible)
EMAIL_ERROR = 0.005        # the confirmation email bounces (visible)


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def one_run(rng: random.Random):
    """Returns (steps that logged 'ok', outcome). outcome is 'correct' or the first thing that went wrong."""
    ok = Counter()
    outcome = "correct"
    misread = rng.random() < MISREAD_DATE
    if rng.random() < SEARCH_ERROR and rng.random() >= RETRY_WORKS:
        return ok, "search failed (visible)"
    ok["search"] += 1
    ok["confirm"] += 1                                        # the user confirms what the agent shows them
    if misread:
        outcome = "wrong date booked (silent)"
    stale = rng.random() < PRICE_CHANGED and rng.random() >= RECHECKS_PRICE
    if rng.random() < BOOKING_ERROR:
        return ok, "booking failed (visible)"
    ok["book"] += 1
    if stale and outcome == "correct":
        outcome = "booked at a fare the user never saw (silent)"
    if rng.random() < EMAIL_ERROR:
        return ok, outcome if outcome != "correct" else "email bounced (visible)"
    ok["email"] += 1
    return ok, outcome


def main() -> None:
    header("1. 99% PER STEP IS NOT 99% PER WORKFLOW")
    print(f"  {'steps':>5}   {'99% per step':>12}   {'99.5% per step':>14}   {'99.9% per step':>14}")
    for n in (1, 5, 10, 20, 50):
        print(f"  {n:5}   {chain_success(0.99, n):12.1%}   {chain_success(0.995, n):14.1%}   {chain_success(0.999, n):14.1%}")
    print("  At 99% per step, a 50-step workflow succeeds about 6 times in 10.")

    header("2. TURNED AROUND: WHAT EACH STEP NEEDS")
    print(f"  {'steps':>5}   {'for 95% end to end':>18}   {'failures allowed per 10,000 steps':>34}")
    for n in (5, 10, 20, 50):
        p = per_step_needed(0.95, n)
        print(f"  {n:5}   {p:18.3%}   {(1 - p) * 10_000:34.0f}")
    print("  Long agent workflows need step reliability that single-call evaluations rarely measure.")

    header("3. WHAT THE TABLE LEAVES OUT: THE TRAVEL AGENT")
    print("  Task: find a flight for next Friday, ask the user to confirm, book it, send the confirmation email.")
    rng = random.Random(15)
    ok_total, outcomes = Counter(), Counter()
    silent = 0
    for _ in range(RUNS):
        ok, outcome = one_run(rng)
        ok_total.update(ok)
        outcomes[outcome] += 1
        silent += "silent" in outcome and ok["email"] == 1
    print(f"\n  {RUNS:,} simulated runs. What the step logs say (share of runs where the step logged 'ok'):")
    for step in ("search", "confirm", "book", "email"):
        print(f"    {step:8} {ok_total[step] / RUNS:6.1%}")
    print("\n  What actually happened:")
    for o, k in outcomes.most_common():
        print(f"    {o:46} {k / RUNS:6.1%}")
    print(f"\n  Every step logs 'ok' in at least {min(ok_total.values()) / RUNS:.1%} of runs, but only "
          f"{outcomes['correct'] / RUNS:.1%} of trips are right.")
    print(f"  {silent / RUNS:.1%} of runs end with every step 'ok', a confident final email and the wrong trip:")
    print("  a small early misunderstanding (the date) or stale context (the fare) travels through every")
    print("  later step. Per-call checks cannot see it. Only checking the path against the task can.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
