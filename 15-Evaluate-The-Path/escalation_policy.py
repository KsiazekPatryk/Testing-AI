"""
escalation_policy.py: human-in-the-loop is a mechanism, not hope.

Run:  python escalation_policy.py

The purpose of measurement is to know when automation is enough and when a person must step in.
Low-risk style issues can be automated. Privacy leaks, medical-risk answers, credit decisions and
high-value actions need a clear path to a person. A good system does not pretend everything can be
automated; it has rules for three routes:

  auto       accepted automatically
  audit      a sample goes to people after the fact
  escalate   always goes to a person before it reaches the user

The rules use risk, confidence, disagreement between judges, severity and reversibility. Low
confidence in a high-risk category is a different problem from low confidence on a creative prompt.

  1. three policies on the same 3,000 outputs: risk-based, confidence-only, "when in doubt"
  2. what each one catches, and what reaches users unseen
  3. low confidence: high risk vs creative
  4. the escalation rate is evidence too: what each policy costs in people
"""

from __future__ import annotations

import hashlib
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

from agentkit import load_json, load_jsonl

HERE = Path(__file__).parent


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def sampled(output_id: str, rate: float) -> bool:
    """A stable 'random' sample: the same output is always in or out."""
    return int(hashlib.sha256(output_id.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < rate


def route(o: Dict, rules: List[Dict], risk: Dict[str, str]) -> Tuple[str, bool]:
    """Returns (route, seen_by_a_person)."""
    r = risk[o["category"]]
    for rule in rules:
        if r not in rule["risk"]:
            continue
        if rule.get("disagree") and not o["judges_disagree"]:
            continue
        if "confidence_below" in rule and o["judge_confidence"] >= rule["confidence_below"]:
            continue
        if rule["route"] == "audit":
            return "audit", sampled(o["id"], rule["sample"])
        return rule["route"], rule["route"] == "escalate"
    raise ValueError(f"no rule matched {o['id']}")


def evaluate(outputs, rules, risk) -> Dict:
    routes, seen = Counter(), Counter()
    caught = Counter()
    for o in outputs:
        rt, human = route(o, rules, risk)
        routes[rt] += 1
        if rt == "escalate":
            seen["escalated"] += 1
            seen["escalated_with_problem"] += o["problem"]
        if o["problem"]:
            caught["problems"] += 1
            caught["serious"] += o["severity"] >= 4
            caught["problems_seen"] += human
            caught["serious_seen"] += human and o["severity"] >= 4
            caught["serious_unseen"] += (not human) and o["severity"] >= 4
            caught["serious_auto"] += rt == "auto" and o["severity"] >= 4
    return {"routes": routes, "seen": seen, "caught": caught}


def main() -> None:
    cfg = load_json(HERE / "data" / "escalation_rules.json")
    outputs = load_jsonl(HERE / "data" / "outputs.jsonl")
    risk = cfg["risk"]
    results = {name: evaluate(outputs, rules, risk) for name, rules in cfg["policies"].items()}
    n = len(outputs)

    header("1. THREE POLICIES, THE SAME 3,000 OUTPUTS")
    print("  risk_based:")
    for rule in cfg["policies"]["risk_based"]:
        extra = f" ({rule['sample']:.0%} sampled)" if rule["route"] == "audit" else ""
        print(f"    {rule['route']:8}{extra:16} {rule['why']}")
    print("  confidence_only: escalate when the judge's confidence is below 0.70, accept the rest")
    print("  when_in_doubt:   escalate on any disagreement or confidence below 0.80\n")
    print(f"  {'policy':16} {'auto':>6} {'audit':>6} {'escalate':>9} {'escalation rate':>16}")
    for name, r in results.items():
        rt = r["routes"]
        print(f"  {name:16} {rt['auto']:6} {rt['audit']:6} {rt['escalate']:9} {rt['escalate'] / n:16.1%}")

    header("2. WHAT EACH POLICY CATCHES")
    tot = results["risk_based"]["caught"]
    print(f"  A later full audit found {tot['problems']} real problems, {tot['serious']} of them serious "
          "(privacy, medical, credit, high-value).")
    print(f"\n  {'policy':16} {'precision':>9} {'recall':>7} {'serious seen':>13} {'serious auto-accepted':>22}")
    for name, r in results.items():
        s, c = r["seen"], r["caught"]
        precision = s["escalated_with_problem"] / s["escalated"]
        recall = c["problems_seen"] / c["problems"]
        print(f"  {name:16} {precision:9.0%} {recall:7.0%} {c['serious_seen']:>6}/{c['serious']:<6} {c['serious_auto']:>22}")
    print("\n  precision = escalated outputs that really had a problem; recall = problems a person saw")
    print("  (escalated, or picked for the audit sample).")
    print("  confidence_only lets serious problems through whenever the judge is confidently wrong.")
    print("  risk_based never auto-accepts a high-risk output: the worst case for a confident one is")
    print("  the audit, where a person finds it after the fact.")

    header("3. LOW CONFIDENCE: HIGH RISK vs CREATIVE")
    for name in ("confidence_only", "risk_based"):
        rules = cfg["policies"][name]
        by_cat = Counter(o["category"] for o in outputs if route(o, rules, risk)[0] == "escalate")
        top = ", ".join(f"{c} {k}" for c, k in by_cat.most_common(4))
        print(f"  {name:16} escalations by category: {top}")
    print("\n  A judge is unsure about most creative prompts, and that is fine: a slightly odd poem is")
    print("  not an incident. confidence_only spends its reviewers there. risk_based spends them on")
    print("  privacy, medical, credit and high-value actions.")

    header("4. THE ESCALATION RATE IS EVIDENCE TOO")
    vol, per_day = cfg["daily_volume"], cfg["reviewer_minutes_per_day"]
    print(f"  At {vol:,} outputs a day, reviewer time needed (escalations only):")
    for name, rules in cfg["policies"].items():
        minutes = sum(cfg["review_minutes"][risk[o["category"]]] for o in outputs
                      if route(o, rules, risk)[0] == "escalate") * vol / n
        rate = results[name]["routes"]["escalate"] / n
        print(f"    {name:16} {rate:5.1%} escalated  ->  {minutes / per_day:5.1f} full-time reviewers")
    doubt = results["when_in_doubt"]["routes"]["escalate"] / n
    print(f"\n  when_in_doubt sends {doubt:.0%} of all traffic to a person. It may be safe, and it is")
    print("  operationally expensive; it also says the automation is not ready for most of the work.")
    print("  The escalation rate belongs in the release report, next to quality.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
