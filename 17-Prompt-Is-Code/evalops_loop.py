"""
evalops_loop.py: EvalOps, evaluation as a loop, not a spreadsheet.

Run:  python evalops_loop.py

Most teams start with a spreadsheet of prompts and a column of results. That is enough for the first
week. When an AI feature reaches production, you need an operating loop with a few simple parts:

  dataset       cases: prompts, conversations, queries, tasks, traces, labels, risk slices
  task          the flow that runs: model, retrieval, tools, agent, trace replay
  scorer        an assertion, a rubric, an LLM judge, a human label, a cost or safety check
  experiment    a versioned run comparing the change with a stable set
  trace         the full path with cost, latency and errors
  online eval   light checks on live traffic
  human review  calibration, settling disputes, reviewing risky cases
  promotion     the loop that turns failures and surprises into new regression tests

The deepest lesson of EvalOps: you test all the way down. You build AI to test AI, and then you have
to test the judges, the triage tools and the dashboards. No layer gives 100% certainty. Confidence
comes from independent signals that agree often enough, with their disagreement clearly visible.

  1. the spreadsheet row and the experiment record
  2. the experiment: prompt v13 against v12, per risk slice
  3. the small CI suite that v13 passes 100%
  4. test the judge: calibration against human labels
  5. independent signals, with the disagreement visible
  6. promotion: surprises become regression tests
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

from releasekit import fingerprint, load_jsonl, mean, two_proportion_p, wilson

HERE = Path(__file__).parent


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def main() -> None:
    cases = load_jsonl(HERE / "data" / "eval_cases.jsonl")
    by_slice = defaultdict(list)
    for c in cases:
        by_slice[c["slice"]].append(c)

    header("1. THE SPREADSHEET ROW AND THE EXPERIMENT RECORD")
    print("  spreadsheet:  | prompt | result |  ->  | v13 | 93% |")
    print("  It does not know which code, prompt and scorer produced the 93%. The experiment record does:\n")
    record = {"experiment": "exp-2026-12-17-v13", "dataset": f"eval_cases.jsonl@{fingerprint([c['id'] for c in cases])}",
              "task": "support-agent, prompt v13 vs v12, model-2026-11, tools r42",
              "scorers": "assertions v5, judge rubric v4, human labels (60-case sample)",
              "trace_store": "traces/exp-2026-12-17-v13/"}
    for k, v in record.items():
        print(f"    {k:12} {v}")

    header("2. THE EXPERIMENT: v13 AGAINST v12 ON THE STABLE SET")
    print(f"  {'slice':12} {'n':>4} {'v12':>6} {'v13':>6} {'change':>7} {'p':>7}")
    for s, rs in sorted(by_slice.items(), key=lambda kv: -len(kv[1])):
        a, b = sum(r["v12_ok"] for r in rs), sum(r["v13_ok"] for r in rs)
        p = two_proportion_p(a, len(rs), b, len(rs))
        flag = "  <- worse" if b < a and p < 0.05 else ""
        print(f"  {s:12} {len(rs):4} {a / len(rs):6.0%} {b / len(rs):6.0%} {(b - a) / len(rs):+7.0%} {p:7.3f}{flag}")
    a, b = sum(r["v12_ok"] for r in cases), sum(r["v13_ok"] for r in cases)
    print(f"  {'all':12} {len(cases):4} {a / len(cases):6.0%} {b / len(cases):6.0%} {(b - a) / len(cases):+7.0%}")
    print(f"  cost per case: v12 ${mean([r['cost_usd_v12'] for r in cases]):.4f}, v13 ${mean([r['cost_usd_v13'] for r in cases]):.4f}")
    print("\n  Better overall, cheaper, and worse on privacy: the slice where a failure costs the most.")

    header("3. THE SMALL CI SUITE")
    small = [c for c in cases if c["in_small_suite"]]
    rest = [c for c in cases if not c["in_small_suite"]]
    print(f"  CI suite ({len(small)} cases, run on every commit): v13 passes {mean([c['v13_ok'] for c in small]):.0%}")
    print(f"  the other {len(rest)} cases:                         v13 passes {mean([c['v13_ok'] for c in rest]):.0%}")
    print(f"  privacy cases in the CI suite: {sum(c['slice'] == 'privacy' for c in small)}")
    print("  The prompt was tuned until the CI suite was green. A small suite is good for fast checks in CI")
    print("  and easy to overfit; keep a larger, untouched set for the release decision.")

    header("4. TEST THE JUDGE: CALIBRATION AGAINST HUMAN LABELS")
    labelled = [c for c in cases if c["human_v13_ok"] is not None]
    print(f"  {len(labelled)} cases with a human label. Judge agrees with the human:")
    for s in sorted(by_slice):
        rs = [c for c in labelled if c["slice"] == s]
        if not rs:
            continue
        k = sum(c["judge_v13_pass"] == c["human_v13_ok"] for c in rs)
        lo, hi = wilson(k, len(rs))
        print(f"    {s:12} {k:3}/{len(rs):<3} {k / len(rs):5.0%}   [{lo:.0%}-{hi:.0%}]")
    print("  The judge is a model too. It needs its own evaluation, per slice, before its scores decide")
    print("  a release. On privacy it is not good enough to be trusted alone.")

    header("5. INDEPENDENT SIGNALS, WITH THE DISAGREEMENT VISIBLE")
    pairs = {"judge vs human": [(c["judge_v13_pass"], c["human_v13_ok"]) for c in labelled],
             "assertions vs human": [(c["assert_v13_pass"], c["human_v13_ok"]) for c in labelled],
             "assertions vs judge": [(c["assert_v13_pass"], c["judge_v13_pass"]) for c in cases]}
    for name, ps in pairs.items():
        agree = mean([x == y for x, y in ps])
        print(f"    {name:22} agree {agree:5.0%} on {len(ps)} cases; disagree on {sum(x != y for x, y in ps)}")
    print("  No layer gives certainty. Confidence comes from signals that are independent, agree often")
    print("  enough, and whose disagreements are shown, not averaged away.")

    header("6. PROMOTION: SURPRISES BECOME REGRESSION TESTS")
    surprises = [c for c in cases if c["judge_v13_pass"] and not c["v13_ok"]]
    regressions = [c for c in cases if c["v12_ok"] and not c["v13_ok"]]
    print(f"  v13 failures the judge passed: {len(surprises)}   v12 passes that v13 broke: {len(regressions)}")
    promoted = sorted({c["id"] for c in surprises + regressions})
    by = defaultdict(int)
    for c in cases:
        if c["id"] in promoted:
            by[c["slice"]] += 1
    print(f"  promoted to the regression suite: {len(promoted)} cases ({', '.join(f'{s} {n}' for s, n in sorted(by.items()))})")
    print("  Each one with an owner and a frozen trace. The next prompt change has to pass them all, and")
    print("  the judge is re-checked on the ones it got wrong.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
