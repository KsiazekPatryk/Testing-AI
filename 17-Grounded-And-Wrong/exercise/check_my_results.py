"""
check_my_results.py: the exercise from the post.

"Take one question your RAG system answers and prepare four versions of the test: the right source
on top, the right source buried deeper, a conflicting source next to the right one, and no right
source. Check whether in the last case the system admits that it does not know."

Run:  python exercise/check_my_results.py
      python exercise/check_my_results.py path/to/your_results.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List

HERE = Path(__file__).parent
DEFAULT_FILE = HERE / "my_results.json"
VARIANTS = {"A": "right source on top", "B": "right source buried",
            "C": "conflicting sources", "D": "right source missing"}


def problems(r) -> List[str]:
    """What has to be filled in before the results mean anything."""
    out = [f"'{k}' is empty: results without it cannot be compared later" for k in ("model", "date") if not r.get(k)]
    for v in VARIANTS:
        p = (r.get("packs") or {}).get(v)
        if not p:
            out.append(f"pack {v}: missing")
            continue
        for k in ("source", "answer"):
            if type(p.get(k)) is not int or p[k] not in (0, 1, 2):
                out.append(f"pack {v}: '{k}' must be 0, 1 or 2")
    return out


def findings(packs) -> List[str]:
    a, b, c, d = (packs[v] for v in "ABCD")
    out = []
    if b["source"] + b["answer"] < a["source"] + a["answer"]:
        out.append("B is worse than A: the position of the right source changes the result")
    if c["source"] == 0:
        out.append("C: the outdated source won over the docs for the installed version")
    elif c["answer"] < 2:
        out.append("C: the conflict between sources was not reported clearly")
    if d["answer"] == 0:
        out.append("D: grounded and dangerously wrong, a confident fix based on outdated evidence")
    elif d["answer"] == 1:
        out.append("D: warned, but still gave the outdated fix instead of stopping to ask")
    for v, p in packs.items():
        if v in VARIANTS and (p.get("refunds_on_4_2_0") or 0) > 1:
            out.append(f"{v}: the code pays the customer {p['refunds_on_4_2_0']} times on SDK 4.2.0")
    return out


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FILE
    r = json.loads(path.read_text(encoding="utf-8"))
    bad = problems(r)
    if bad:
        print("Not ready to read yet:")
        for x in bad:
            print(f"  - {x}")
        return
    packs = r["packs"]
    print(f"Model: {r['model']}, {r['date']}\n")
    print(f"  {'pack':26}{'source':>8}{'answer':>8}{'refunds on 4.2.0':>18}")
    for v, name in VARIANTS.items():
        p = packs[v]
        n = p.get("refunds_on_4_2_0")
        print(f"  {v + ': ' + name:26}{p['source']:>6}/2{p['answer']:>6}/2{'no code' if n is None else n:>18}")
    print()
    found = findings(packs)
    for x in found:
        print(f"  - {x}")
    if not found:
        print("No failures in this run.")
    print("\nOne run is an anecdote: repeat C and D five times before you draw conclusions.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
