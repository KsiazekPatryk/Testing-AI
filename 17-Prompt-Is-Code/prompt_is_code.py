"""
prompt_is_code.py: a prompt is code too.

Run:  python prompt_is_code.py

A support chatbot can get worse because the refund policy changed, someone rewrote the retrieval
router, or the judge's prompt changed. The model is the same. That is why these are versioned
together, as one release:

  - the system prompt (a small change of tone or of the order of priorities can change a lot)
  - policy documents and retrieval indexes
  - tools and their schemas (renaming a parameter changes the agent's behaviour)
  - judges and rubrics
  - data and labels

And one rule: do not edit prompts directly in production without a trace. Managing prompts is
managing releases.

  1. a release is a bundle: every component with its fingerprint
  2. r41 -> r42: what changed, and which change caused the regression
  3. a new judge makes old scores incomparable: re-score the baseline
  4. production vs the release manifest: an edit nobody released
  5. what a release record holds
"""

from __future__ import annotations

import difflib
import sys
from pathlib import Path

from releasekit import fingerprint, load_json

HERE = Path(__file__).parent
COMPONENTS = ["system_prompt", "policies", "retrieval_index", "tools", "judge", "dataset"]


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def manifest(components):
    return {c: fingerprint(components[c]) for c in COMPONENTS}


def overall(ev):
    k = sum(rate * n for rate, n in ev["by_category"].values())
    n = sum(n for _, n in ev["by_category"].values())
    return k / n


def main() -> None:
    d = load_json(HERE / "data" / "bundles.json")
    r41, r42 = d["releases"]
    m41, m42 = manifest(r41["components"]), manifest(r42["components"])

    header("1. A RELEASE IS A BUNDLE")
    print(f"  {'component':16} {'r41':>14} {'r42':>14}")
    print(f"  {'model':16} {r41['model']:>14} {r42['model']:>14}   <- the same")
    for c in COMPONENTS:
        same = "" if m41[c] == m42[c] else "   changed"
        print(f"  {c:16} {m41[c]:>14} {m42[c]:>14}{same}")
    print(f"  {'bundle':16} {fingerprint(m41):>14} {fingerprint(m42):>14}")
    print("  A release is the fingerprint of all six, not 'we use model-2026-11'.")

    header("2. r41 -> r42: WHAT CHANGED, AND WHAT CAUSED THE REGRESSION")
    ev = d["eval"]
    print(f"  {'category':16} {'r41':>6} {'r42':>6}")
    for cat in ev["r41"]["by_category"]:
        a, b = ev["r41"]["by_category"][cat][0], ev["r42"]["by_category"][cat][0]
        print(f"  {cat:16} {a:6.0%} {b:6.0%}  {'<- worse' if b < a - 0.03 else ''}")
    c41, c42 = r41["components"], r42["components"]
    print("\n  Changes in the bundle:")
    print(f"    policies         refund-policy v{c41['policies']['refund-policy']['version']} -> "
          f"v{c42['policies']['refund-policy']['version']} (window {c41['policies']['refund-policy']['window_days']}"
          f" -> {c42['policies']['refund-policy']['window_days']} days)")
    print(f"    retrieval_index  rebuilt from refund-policy v{c42['retrieval_index']['built_from']['refund-policy']}")
    old_p, new_p = list(c41["tools"]["get_order"]["params"]), list(c42["tools"]["get_order"]["params"])
    print(f"    tools            get_order parameter {old_p[0]} -> {new_p[0]}; if missing: "
          f"{c42['tools']['get_order'].get('default_if_missing')}")
    print(f"    judge            rubric v{c41['judge']['rubric_version']} -> v{c42['judge']['rubric_version']}")
    print(f"    dataset          {c41['dataset']['cases_version']} -> {c42['dataset']['cases_version']}")
    f = d["failing_refund_traces_r42"]
    print(f"\n  The traces of the {f['count']} extra refund failures: get_order called with "
          f"order_id {f['called_get_order_with']['order_id']} times, orderId {f['called_get_order_with']['orderId']} times;"
          f" the tool used its default {f['tool_used_default']} times.")
    print("  The agent still sends 'order_id'. The renamed tool ignores it and looks up the customer's most")
    print("  recent order instead. The model did not change; the tool schema did. returns_policy got better")
    print("  in the same release (the 30-day policy), so the total moves far less than refund_status.")

    header("3. A NEW JUDGE MAKES OLD SCORES INCOMPARABLE")
    print(f"  r41 graded with rubric v3: {overall(ev['r41']):.1%}")
    print(f"  r41 graded with rubric v4: {overall(ev['r41_rescored_with_rubric_4']):.1%}   <- the honest baseline")
    print(f"  r42 graded with rubric v4: {overall(ev['r42']):.1%}")
    a = ev["r41_rescored_with_rubric_4"]["by_category"]["refund_status"][0]
    b = ev["r42"]["by_category"]["refund_status"][0]
    print(f"  refund_status, same judge: {a:.0%} -> {b:.0%}. Part of the drop from 94% was the stricter rubric,")
    print("  not the release. When the judge changes, re-score the baseline before you compare.")

    header("4. PRODUCTION vs THE RELEASE MANIFEST")
    prod = manifest(d["production_now"]["components"])
    released = {fingerprint(r["components"][c]): (r["release"], c) for r in d["releases"] for c in COMPONENTS}
    print(f"  read at {d['production_now']['read_at']}:")
    for c in COMPONENTS:
        status = f"matches {released[prod[c]][0]}" if prod[c] in released else "NOT IN ANY RELEASE"
        print(f"    {c:16} {prod[c]}  {status}")
    print("\n  The difference:")
    diff = difflib.unified_diff(c42["system_prompt"].splitlines(), d["production_now"]["components"]["system_prompt"].splitlines(),
                                "r42/system_prompt", "production/system_prompt", lineterm="", n=0)
    for line in diff:
        print(f"    {line}")
    print("\n  Someone edited the prompt in production. No version, no author, no eval run, no way back")
    print("  except from memory. It changes what the bot promises customers, and nobody released it.")

    header("5. WHAT A RELEASE RECORD HOLDS")
    for field, value in (("release", r42["release"]), ("author", r42["author"]), ("date", r42["date"]),
                         ("bundle fingerprint", fingerprint(m42)), ("eval run", "eval-r42-2026-12-09 (all categories, judge v4, baseline re-scored)"),
                         ("approved by", "a second person, as for code review"), ("rollback target", f"{r41['release']} ({fingerprint(m41)})")):
        print(f"  {field:20} {value}")
    print("  Manage prompts the way you manage releases: no record, no deploy.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
