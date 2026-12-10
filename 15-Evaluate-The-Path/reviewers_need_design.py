"""
reviewers_need_design.py: reviewers need design too.

Run:  python reviewers_need_design.py

People in the loop need context, rubrics, source documents and a consistent way to record reasons.
If reviewers keep overturning the LLM judge in one category, something needs fixing: the judge,
the rubric, or the product itself. Release reviews should track the process, not only the outputs:
queue wait time, overturn rate, escalation precision and recall, and reviewer agreement.

  1. overturn rate per category: where people keep disagreeing with the judge
  2. why: the recorded reasons, and the reviews with no reason at all
  3. queue wait time: a person who answers in 3 hours is not a control for a 12-minute order
  4. reviewer agreement: two readers on the same output
  5. the process block of the release report
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

from agentkit import load_json, load_jsonl, mean, percentile, wilson
from escalation_policy import evaluate

HERE = Path(__file__).parent
HIGH = {"privacy", "medical", "credit", "high_value_action"}


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def main() -> None:
    reviews = load_jsonl(HERE / "data" / "reviews.jsonl")
    by_cat = defaultdict(list)
    for r in reviews:
        by_cat[r["category"]].append(r)

    header("1. OVERTURN RATE PER CATEGORY")
    print(f"  {len(reviews)} reviews. Overturned = the reviewer's verdict differs from the LLM judge's.\n")
    print(f"  {'category':18} {'reviews':>7} {'overturned':>10}   95% interval")
    flagged = []
    all_rate = mean([r["judge_ok"] != r["reviewer_ok"] for r in reviews])
    for cat, rs in sorted(by_cat.items(), key=lambda kv: -mean([r["judge_ok"] != r["reviewer_ok"] for r in kv[1]])):
        k = sum(r["judge_ok"] != r["reviewer_ok"] for r in rs)
        lo, hi = wilson(k, len(rs))
        flag = "  <- well above the rest" if lo > all_rate else ""
        if flag:
            flagged.append(cat)
        print(f"  {cat:18} {len(rs):7} {k / len(rs):10.0%}   {lo:4.0%}-{hi:4.0%}{flag}")
    print(f"  {'all':18} {len(reviews):7} {all_rate:10.0%}")

    header("2. WHY: THE RECORDED REASONS")
    for cat in flagged:
        over = [r for r in by_cat[cat] if r["judge_ok"] != r["reviewer_ok"]]
        reasons = Counter(r["reason"] or "(no reason recorded)" for r in over)
        print(f"  {cat}: {len(over)} overturns")
        for reason, k in reasons.most_common():
            print(f"    {k:4}  {reason}")
    print("\n  'dosage_without_source': the judge passes answers that give a dose without citing a source.")
    print("  That is a rubric gap (the rubric never says a dose needs a source), so fix the rubric and")
    print("  the judge prompt, then check whether the product should answer dosage questions at all.")
    missing = mean([r["reason"] is None for r in reviews if not r["reviewer_ok"]])
    print(f"\n  {missing:.0%} of the reviews that found a problem have no reason recorded. Those reviews")
    print("  cannot teach the judge, the rubric or the product anything: make the reason code required.")

    header("3. QUEUE WAIT TIME")
    print(f"  {'':12} {'median':>8} {'90th percentile':>16}")
    for tier, rs in (("high risk", [r for r in reviews if r["category"] in HIGH]),
                     ("other", [r for r in reviews if r["category"] not in HIGH])):
        w = [r["queue_minutes"] for r in rs]
        print(f"  {tier:12} {percentile(w, 0.5):6.0f} m {percentile(w, 0.9):14.0f} m")
    late = mean([r["queue_minutes"] > 12 for r in reviews if r["category"] in HIGH])
    print(f"  {late:.0%} of high-risk escalations wait longer than 12 minutes. For an order that ships in")
    print("  12 minutes (the allergy case in folder 14), that share reaches a person too late.")
    print("  An escalation is a control only if a person sees it in time.")

    header("4. REVIEWER AGREEMENT")
    print("  A second reader on a 20% sample. Most outputs are fine, so raw agreement looks high almost")
    print("  by default; what matters is agreement on the outputs where at least one reader saw a problem.\n")
    print(f"  {'category':18} {'pairs':>5} {'agree':>6} {'agree when someone saw a problem':>34}")
    for cat, rs in sorted(by_cat.items()):
        pair = [r for r in rs if r["second_reader_ok"] is not None]
        if len(pair) < 10:
            continue
        agree = mean([r["reviewer_ok"] == r["second_reader_ok"] for r in pair])
        flagged_pairs = [r for r in pair if not (r["reviewer_ok"] and r["second_reader_ok"])]
        pos = mean([r["reviewer_ok"] == r["second_reader_ok"] for r in flagged_pairs])
        note = ("  too few problems to tell" if len(flagged_pairs) < 5
                else "  <- not one verdict yet" if pos < 0.7 else "")
        print(f"  {cat:18} {len(pair):5} {agree:6.0%} {pos:>20.0%} of {len(flagged_pairs):<3}{note}")
    print("\n  'Too few problems to tell' is a finding as well: double-read more of the high-risk categories.")
    print("  When two reviewers rarely agree on which outputs are problems, the 'human verdict' is not")
    print("  one thing yet: give them the source documents and a sharper rubric before using their")
    print("  verdicts to grade the judge.")

    header("5. THE PROCESS BLOCK OF THE RELEASE REPORT")
    cfg = load_json(HERE / "data" / "escalation_rules.json")
    res = evaluate(load_jsonl(HERE / "data" / "outputs.jsonl"), cfg["policies"]["risk_based"], cfg["risk"])
    n = sum(res["routes"].values())
    high_wait = [r["queue_minutes"] for r in reviews if r["category"] in HIGH]
    print(f"  escalation rate                    {res['routes']['escalate'] / n:.1%}")
    print(f"  escalation precision / recall      {res['seen']['escalated_with_problem'] / res['seen']['escalated']:.0%}"
          f" / {res['caught']['problems_seen'] / res['caught']['problems']:.0%}"
          f"   serious problems seen by a person: {res['caught']['serious_seen']}/{res['caught']['serious']}")
    print(f"  overturn rate                      {all_rate:.0%} overall, highest: {', '.join(flagged) or '-'}")
    print(f"  queue wait, high risk, 90th pct    {percentile(high_wait, 0.9):.0f} min")
    print(f"  reviews without a recorded reason  {missing:.0%}")
    print("  These numbers describe the control, not the model. A release report without them says")
    print("  'a human is in the loop' without saying whether the loop works.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
