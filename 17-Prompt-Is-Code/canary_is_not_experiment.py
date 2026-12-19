"""
canary_is_not_experiment.py: a canary is not an experiment.

Run:  python canary_is_not_experiment.py

A canary is for risk control. An experiment is for causal measurement. Sending 1% of traffic to a
new model does not automatically create a clean A/B test. If you want an experiment:

  1. randomize the right unit: if the agent remembers the customer between conversations,
     randomizing single messages breaks their history. Randomize users, accounts or whole teams
  2. pick one primary outcome up front, and add guardrail metrics: a new model can lower cost and
     raise frustration, wrong refunds and repeat contacts within a week
  3. do not stop at the first p < 0.05: fix the analysis date or the stopping rules up front
  4. expect a novelty effect: run long enough to cover weekdays and seasonality
  5. remember the canary population is biased on purpose: employees and friendly customers are not
     the whole user base

All five are simulations with a fixed seed: the numbers are illustrations, not measurements.
"""

from __future__ import annotations

import math
import random
import sys

from releasekit import mean, two_proportion_p


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def randomization_unit(rng: random.Random) -> None:
    header("1. RANDOMIZE THE RIGHT UNIT")
    true_lift, history_penalty = 0.04, 0.06
    print(f"  The new agent truly resolves {true_lift:.0%} more conversations, if it sees a consistent history.")
    print(f"  A user whose messages alternate between agents loses {history_penalty:.0%} on both: each agent sees")
    print("  a history the other one wrote.\n")
    for unit in ("message", "user"):
        ok = {"A": [0, 0], "B": [0, 0]}
        for _ in range(6000):
            msgs = 6
            if unit == "user":
                arms = [rng.choice("AB")] * msgs
            else:
                arms = [rng.choice("AB") for _ in range(msgs)]
            mixed = len(set(arms)) > 1
            for arm in arms:
                p = 0.70 + (true_lift if arm == "B" and not mixed else 0) - (history_penalty if mixed else 0)
                ok[arm][0] += rng.random() < p
                ok[arm][1] += 1
        a, b = ok["A"][0] / ok["A"][1], ok["B"][0] / ok["B"][1]
        print(f"  randomize by {unit:7}  A {a:.1%}  B {b:.1%}  measured lift {b - a:+.1%}   (true lift {true_lift:+.1%})")
    print("\n  By message, almost every user gets both agents: both arms look worse and the lift disappears,")
    print("  because the new agent's advantage needs its own history. The users who live through")
    print("  that experiment get a broken agent. Randomize at the level where memory lives.")


def guardrails() -> None:
    header("2. ONE PRIMARY OUTCOME UP FRONT, PLUS GUARDRAILS")
    rows = [("cost per conversation", 0.036, 0.029, "lower is better"),
            ("resolved without a repeat contact in 7 days (PRIMARY)", 0.812, 0.794, "higher is better"),
            ("frustration signals (repeated question, 'agent!')", 0.041, 0.058, "guardrail"),
            ("wrong refunds per 1,000 conversations", 0.9, 1.6, "guardrail"),
            ("repeat contacts within 7 days", 0.121, 0.139, "guardrail")]
    print(f"  {'metric':54} {'old':>7} {'new':>7}")
    for name, old, new, kind in rows:
        print(f"  {name:54} {old:7} {new:7}   {kind}")
    print("\n  Choose the metric after seeing the results and 'cost down 19%' ships the new model. The primary")
    print("  outcome chosen beforehand went down, and three guardrails went the wrong way. Write the primary")
    print("  outcome and the guardrail limits into the experiment plan before the first user sees it.")


def peeking(rng: random.Random) -> None:
    header("3. DO NOT STOP AT THE FIRST p < 0.05")
    sims, days, per_day, p = 1000, 28, 500, 0.20
    stopped_early = fixed = 0
    for _ in range(sims):
        ka = kb = n = 0
        hit = False
        for _ in range(days):
            n += per_day
            ka += int(round(rng.gauss(per_day * p, math.sqrt(per_day * p * (1 - p)))))
            kb += int(round(rng.gauss(per_day * p, math.sqrt(per_day * p * (1 - p)))))
            if not hit and two_proportion_p(ka, n, kb, n) < 0.05:
                hit = True
        stopped_early += hit
        fixed += two_proportion_p(ka, n, kb, n) < 0.05
    print(f"  {sims} A/A experiments: both arms identical, so every 'significant' result is false.")
    print(f"    analysed once, on the date fixed up front:   {fixed / sims:5.1%} false positives")
    print(f"    checked daily, stopped at the first p < 0.05: {stopped_early / sims:5.1%} false positives")
    print("  Fix the analysis date, or use a sequential method with stopping rules written down before the")
    print("  start.")


def novelty(rng: random.Random) -> None:
    header("4. THE NOVELTY EFFECT, AND THE WEEK")
    weekly = [0.060, 0.030, 0.012, 0.008]
    weekday = [0.0, 0.0, 0.0, 0.0, -0.01, 0.02, 0.025]
    print("  Users play with a new assistant first and change behaviour later. Daily lift in engagement:\n")
    means = []
    for w, base in enumerate(weekly):
        days = [base + weekday[d] + rng.gauss(0, 0.004) for d in range(7)]
        means.append(mean(days))
        bar = " ".join(f"{x:+.1%}" for x in days)
        print(f"    week {w + 1}: {bar}   mean {means[-1]:+.1%}")
    print(f"\n  A one-week experiment reports {means[0]:+.1%}. By week 4 the effect is {means[3]:+.1%}.")
    print("  A three-day experiment that ends on a Sunday reports the weekend, not the product.")
    print("  Run long enough to see the effect settle and to cover whole weeks.")


def biased_canary() -> None:
    header("5. THE CANARY POPULATION IS BIASED ON PURPOSE")
    groups = {"employees": (0.30, 0.02, 0.92, 0.95), "friendly beta customers": (0.50, 0.08, 0.88, 0.91),
              "everyone else": (0.20, 0.90, 0.78, 0.74)}
    print(f"  {'group':24} {'canary share':>12} {'all users':>10} {'old':>6} {'new':>6}")
    for g, (cs, us, old, new) in groups.items():
        print(f"  {g:24} {cs:12.0%} {us:10.0%} {old:6.0%} {new:6.0%}")
    canary = sum(cs * (new - old) for cs, _, old, new in groups.values())
    everyone = sum(us * (new - old) for _, us, old, new in groups.values())
    print(f"\n  effect in the canary:          {canary:+.1%}")
    print(f"  effect on the whole user base: {everyone:+.1%}")
    print("  The canary was chosen to limit risk, and it did. It cannot also tell you the effect on everyone:")
    print("  that needs a randomized experiment on the population the product will actually serve.")


def main() -> None:
    randomization_unit(random.Random(17))
    guardrails()
    peeking(random.Random(17))
    novelty(random.Random(17))
    biased_canary()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
