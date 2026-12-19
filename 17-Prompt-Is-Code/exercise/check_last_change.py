"""
check_last_change.py: the exercise from the post.

"Find the last time someone changed the system prompt or a policy document in your system, and answer:
   - Does the change have a version and an author?
   - Did it go through an evaluation before deployment?
   - Can you go back to the previous version within minutes, and have you ever practised it?"

Run:  python exercise/check_last_change.py
      python exercise/check_last_change.py path/to/your_change.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List, Tuple

HERE = Path(__file__).parent
DEFAULT_FILE = HERE / "my_last_change.json"
MINUTES = 15


def check(c) -> List[Tuple[str, str, List[str]]]:
    out = []
    f = []
    if not c.get("version"):
        f.append("no version: you cannot say what is running, or what to go back to")
    if not c.get("author"):
        f.append("no author: nobody to ask why it changed")
    if not c.get("reviewed_by"):
        f.append("no second reader: a prompt change went out without the review a code change would get")
    out.append(("Version and author?", "GAP" if f else "OK",
                f or [f"version {c['version']} by {c['author']}, reviewed by {c['reviewed_by']}"]))

    f = []
    if not c.get("eval_run_before_deploy"):
        f.append("no eval run before deployment: the first test was production")
    elif not c.get("eval_covered_risky_slices"):
        f.append("the eval did not cover the risky slices (privacy, refunds, safety)")
    out.append(("Evaluated before deployment?", "GAP" if f else "OK",
                f or [f"eval run {c['eval_run_before_deploy']}, risky slices included"]))

    f = []
    if not c.get("previous_version_available"):
        f.append("the previous version is not stored: going back means rewriting it from memory")
    m = c.get("minutes_to_revert")
    if m is None:
        f.append("nobody knows how long a revert takes")
    elif m > MINUTES:
        f.append(f"a revert takes {m} minutes, more than {MINUTES}")
    if not c.get("revert_last_practised"):
        f.append("the revert has never been practised")
    out.append((f"Back to the previous version within {MINUTES} minutes, practised?", "GAP" if f else "OK",
                f or [f"{m} minutes, last practised {c['revert_last_practised']}"]))
    return out


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FILE
    c = json.loads(path.read_text(encoding="utf-8"))
    print(f"Change: {c.get('change', path.name)}  ({c.get('changed_at', '?')})\n")
    results = check(c)
    for i, (q, status, findings) in enumerate(results, 1):
        print(f"  {i}. {q:56} {status}")
        for x in findings:
            print(f"     - {x}")
    gaps = sum(s == "GAP" for _, s, _ in results)
    print()
    if gaps:
        print(f"{gaps} of 3 questions have gaps. A prompt is code: no version, no eval and no way back is")
        print("exactly what nobody would accept for a code change.")
    else:
        print("All three answered. Now check the policy documents and the judge's rubric the same way.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
