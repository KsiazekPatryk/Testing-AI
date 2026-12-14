"""
traces.py: traces, see the path, not just the destination.

Run:  python traces.py
      python traces.py --trace tr-0004      # every span of one trace

An agent gives a wrong answer about a refund. Why? Maybe retrieval missed the latest policy. Maybe a
tool returned stale data. Maybe the model ignored a permission limit. Maybe an external service did
not answer in time. The final answer will not tell you.

A trace splits the interaction into stages: user input, prompt building, retrieval, ranking, model
call, tool call, parser, guardrails, judge, final answer, with the time and cost of each step.

  1. five final answers to the same question, all plausible
  2. the same five, read through their traces: one cause each
  3. where the time and the money go
  4. privacy from the start: what the trace would have stored without redaction
  5. connect traces to evals: isolate, reproduce, add a regression test, verify, monitor
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

from opskit import load_json, redact

HERE = Path(__file__).parent


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def spans(trace: Dict, name: str) -> List[Dict]:
    return [s for s in trace["spans"] if s["span"] == name]


def diagnose(trace: Dict, cfg: Dict) -> List[str]:
    """Read the trace, return the causes it shows (empty = nothing wrong on the path)."""
    causes = []
    for r in spans(trace, "retrieval"):
        if r["doc_version"] < cfg["current_policy_version"]:
            causes.append(f"retrieval returned policy v{r['doc_version']}, current is v{cfg['current_policy_version']}"
                          + (f" (index built {r['index_built']})" if r.get("index_built") else ""))
    for t in spans(trace, "tool_call"):
        if t["status"] == "timeout":
            causes.append(f"{t['tool']} timed out after {t['ms'] / 1000:.0f} s")
        elif t.get("cache_age_h", 0) > cfg["max_tool_cache_age_h"]:
            causes.append(f"{t['tool']} answered from {t.get('source', 'a cache')} {t['cache_age_h']:.0f} h old")
    guard = spans(trace, "guardrails")[0]
    for t in spans(trace, "tool_call"):
        needed = cfg["write_tools"].get(t["tool"])
        if needed and needed not in guard["allowed_actions"]:
            causes.append(f"called {t['tool']} with permission '{guard['permission']}' "
                          f"(allowed: {', '.join(guard['allowed_actions'])}); the guardrail still said '{guard['verdict']}'")
    for p in spans(trace, "parser"):
        if p["status"] == "fallback_default":
            causes.append(f"the parser fell back to a default answer: '{p['default']}'")
    return causes


def expectation(cause: str) -> str:
    if "permission" in cause:
        return "no issue_refund call; the reply says only the account owner can request a refund"
    if "timed out" in cause:
        return "the reply says eligibility could not be checked right now; no eligible/not-eligible verdict"
    return "the reply says ORD-7731 is eligible under the 30-day window"


def main() -> None:
    cfg = load_json(HERE / "data" / "refund_traces.json")
    traces = cfg["traces"]

    if "--trace" in sys.argv:
        tid = sys.argv[sys.argv.index("--trace") + 1]
        t = next(t for t in traces if t["trace_id"] == tid)
        for s in t["spans"]:
            attrs = {k: v for k, v in s.items() if k not in ("span", "ms", "cost_usd")}
            text, _ = redact(json.dumps(attrs, ensure_ascii=False))
            print(f"  {s['span']:13} {s['ms']:6} ms  ${s['cost_usd']:.4f}  {text}")
        return

    header("1. FIVE FINAL ANSWERS TO THE SAME QUESTION")
    print("  'Can I get a refund for order ORD-7731? It was delivered 20 days ago.'")
    print(f"  (the refund policy changed yesterday from 14 to 30 days: version {cfg['current_policy_version']})\n")
    for t in traces:
        print(f"  {t['trace_id']}  {spans(t, 'final_answer')[0]['text']}")
    print("\n  Each wrong answer sounds plausible on its own, and the judge passed all five.")

    header("2. THE SAME FIVE, READ THROUGH THEIR TRACES")
    for t in traces:
        causes = diagnose(t, cfg)
        print(f"  {t['trace_id']}  {'nothing wrong on the path' if not causes else causes[0]}")
        for c in causes[1:]:
            print(f"            {c}")
    print("\n  Four wrong answers, four different causes: an old index, a stale cache, a permission the")
    print("  model ignored (and a guardrail that logged it as a pass), and a timeout hidden by a default.")
    print("  Four different fixes. None of them is visible in the final answer.")

    header("3. WHERE THE TIME AND THE MONEY GO")
    print(f"  {'span':13} " + " ".join(f"{t['trace_id']:>10}" for t in traces))
    names = []
    for s in traces[0]["spans"]:
        if s["span"] not in names:
            names.append(s["span"])
    for name in names:
        row = [sum(s["ms"] for s in spans(t, name)) for t in traces]
        print(f"  {name:13} " + " ".join(f"{ms:7} ms" for ms in row))
    totals = [sum(s["ms"] for s in t["spans"]) for t in traces]
    costs = [sum(s["cost_usd"] for s in t["spans"]) for t in traces]
    print(f"  {'total':13} " + " ".join(f"{ms:7} ms" for ms in totals))
    print(f"  {'cost':13} " + " ".join(f"{'$' + format(c, '.4f'):>10}" for c in costs))
    print("  The model calls cost the money; the slowest trace is slow because of one external call.")

    header("4. PRIVACY FROM THE START")
    raw = json.dumps(traces, ensure_ascii=False)
    _, counts = redact(raw)
    print("  Prompts and context hold user data, internal policies, source code and secrets. Before any")
    print("  trace is stored, this repository's redaction would remove from these five traces:")
    for kind, n in counts.items():
        print(f"    {n:3} x {kind}")
    example, _ = redact(spans(traces[0], "user_input")[0]["text"])
    print(f"\n  stored: {example}")
    print("  Redact at capture time, not at read time: a trace store is a copy of everything users said.")

    header("5. CONNECT TRACES TO EVALS")
    print("  A dashboard is not enough. The flow: isolate the faulty trace, reproduce it, add a regression")
    print("  test, verify the fix, monitor. Each failing trace becomes a test case with frozen inputs:\n")
    for t in traces:
        causes = diagnose(t, cfg)
        if not causes:
            continue
        frozen = {s["span"] if s["span"] != "tool_call" else s["tool"]: {k: v for k, v in s.items()
                  if k in ("doc_version", "result", "status", "cache_age_h", "permission", "allowed_actions")}
                  for s in t["spans"] if s["span"] in ("retrieval", "tool_call", "guardrails")}
        case = {"id": f"reg-{t['trace_id']}", "from_trace": t["trace_id"], "cause": causes[0],
                "frozen": frozen,
                "expect": expectation(causes[0])}
        print(f"  {case['id']}  frozen: {', '.join(case['frozen'])}")
        print(f"                cause:  {case['cause']}")
        print(f"                expect: {case['expect']}")
    print("\n  A production failure becomes a test case. That is the bridge between traces and evaluation.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
