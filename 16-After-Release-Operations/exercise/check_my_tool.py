"""
check_my_tool.py: the exercise from the post.

"Pick one tool your agent uses (a refund, sending an e-mail, an account change) and check in your logs:
   - Do you see only 'tool called', or the actual state after the action?
   - Does somebody own this signal and know what to do when it changes?
   - What would be the first 'contain' step if this tool started misbehaving?"

Run:  python exercise/check_my_tool.py
      python exercise/check_my_tool.py path/to/your_tool.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List, Tuple

HERE = Path(__file__).parent
DEFAULT_FILE = HERE / "my_tool.json"
STATE_FIELDS = {"actual_state", "state_after", "verified_state"}


def check(t) -> List[Tuple[str, str, List[str]]]:
    """Returns (question, OK / GAP, findings)."""
    out = []
    logged = set(t.get("logged_fields") or [])
    f = []
    if not logged & STATE_FIELDS:
        f.append("the logs record the command and the tool's response, not the state after the action")
    if not t.get("state_before_and_after"):
        f.append("no state before and after: you cannot tell what the action changed")
    if not t.get("independent_verification"):
        f.append("no independent check (a second tool, a read-back, an event from the target system)")
    out.append(("Only 'tool called', or the actual state?", "GAP" if f else "OK",
                f or [f"state after the action, verified by {t['independent_verification']}"]))

    f = []
    if not t.get("owner"):
        f.append(f"nobody owns '{t.get('signal') or 'the signal'}': everyone assumes someone else is watching")
    if not t.get("runbook"):
        f.append("no runbook: the owner would have to invent the response during the incident")
    if not t.get("owner_can_act_without_asking"):
        f.append("the owner cannot act without asking: an alert becomes a meeting")
    out.append(("Does somebody own the signal and know what to do?", "GAP" if f else "OK",
                f or [f"{t['owner']}, runbook {t['runbook']}, may act alone"]))

    f = []
    if not (t.get("contain_step") or "").strip():
        f.append("no first 'contain' step written down (turn the tool off, read-only, route to people?)")
    if not t.get("who_can_trigger_it"):
        f.append("nobody named who can trigger it")
    if t.get("minutes_to_take_effect") is None:
        f.append("unknown how long it takes to take effect")
    if not t.get("last_practised"):
        f.append("never practised: a switch nobody has flipped is a hope, not a control")
    out.append(("What is the first 'contain' step?", "GAP" if f else "OK",
                f or [f"{t['contain_step']} ({t['who_can_trigger_it']}, {t['minutes_to_take_effect']} min, "
                      f"practised {t['last_practised']})"]))
    return out


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FILE
    t = json.loads(path.read_text(encoding="utf-8"))
    print(f"Tool: {t.get('tool', path.name)}\n")
    results = check(t)
    for i, (q, status, findings) in enumerate(results, 1):
        print(f"  {i}. {q:52} {status}")
        for x in findings:
            print(f"     - {x}")
    gaps = sum(s == "GAP" for _, s, _ in results)
    print()
    if gaps:
        print(f"{gaps} of 3 questions have gaps. Start with the first one: if the logs say only that the tool")
        print("was called, every dashboard built on them reports the command, not the result.")
    else:
        print("All three answered. Pick the next tool, and practise the contain step again next quarter.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
