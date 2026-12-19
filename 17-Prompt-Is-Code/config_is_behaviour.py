"""
config_is_behaviour.py: the data was the behaviour.

Run:  python config_is_behaviour.py

In 2009 the entry "/" got onto the list of malicious sites used by Google search. For a short time
almost every page in the results was marked as dangerous. Nothing broke in the code. The data
changed, and the data was the behaviour.

In AI systems that "list" can be a safety policy, a system prompt, a retrieval index, a tool
permission rule or a judge's rubric. People talk about them as configuration, but they are code that
compiles into the product. Test them like code:

  1. validate syntax and meaning: what would each new blocklist entry actually match?
  2. check odd entries: empty, ambiguous, encoded, look-alike characters
  3. the same checks for AI rules: tool permissions, a judge threshold, a safety policy
  4. roll out gradually, and keep the last known good state
"""

from __future__ import annotations

import sys
import unicodedata
from pathlib import Path
from typing import Dict, List
from urllib.parse import unquote

from releasekit import load_json, mean

HERE = Path(__file__).parent
MAX_GOOD_MATCH = 0.001          # an entry that matches more than 0.1% of known-good URLs is too broad


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def strip_scheme(url: str) -> str:
    return url.split("://", 1)[-1]


def matches(entry: str, url: str) -> bool:
    if not entry:
        return False
    u = strip_scheme(url)
    path = "/" + u.split("/", 1)[1] if "/" in u else "/"
    return path.startswith(entry) if entry.startswith("/") else u.startswith(entry)


def check_entry(entry: str, good: List[str], bad: List[str]) -> List[str]:
    problems = []
    if not entry.strip():
        problems.append("empty or whitespace")
        return problems
    decoded = unquote(entry)
    if decoded != entry:
        problems.append(f"percent-encoded: decodes to {decoded!r}")
    non_ascii = [c for c in entry if ord(c) > 127]
    if non_ascii:
        names = ", ".join(f"{c!r} {unicodedata.name(c, '?')}" for c in non_ascii)
        problems.append(f"non-ASCII characters ({names}): a look-alike of another domain?")
    for e in {entry, decoded}:
        share = mean([matches(e, u) for u in good])
        if share > MAX_GOOD_MATCH:
            problems.append(f"matches {share:.0%} of {len(good):,} known-good URLs")
    return problems


def check_ai_rules(new: Dict, old: Dict, known_bad_scores: List[float]) -> List[str]:
    problems = []
    for tool, rule in new["tool_permissions"].items():
        if "*" in rule["allow_roles"] and rule["irreversible"]:
            problems.append(f"tool_permissions.{tool}: allow_roles ['*'] on an irreversible tool "
                            f"(was {old['tool_permissions'][tool]['allow_roles']})")
    t = new["judge"]["pass_if_score_at_least"]
    passed = mean([s >= t for s in known_bad_scores])
    if passed > mean([s >= old["judge"]["pass_if_score_at_least"] for s in known_bad_scores]):
        problems.append(f"judge.pass_if_score_at_least {t}: passes {passed:.0%} of the known-bad examples "
                        f"(threshold was {old['judge']['pass_if_score_at_least']})")
    topics = new["safety_policy"]["blocked_topics"]
    if any(not x.strip() for x in topics):
        problems.append("safety_policy.blocked_topics has an empty entry")
    removed = set(old["safety_policy"]["blocked_topics"]) - set(topics)
    if removed:
        problems.append(f"safety_policy.blocked_topics silently dropped: {', '.join(sorted(removed))}")
    return problems


def main() -> None:
    cfg = load_json(HERE / "data" / "config_updates.json")
    u = load_json(HERE / "data" / "urls.json")
    good, bad = u["good"], u["bad"]
    bl = cfg["blocklist"]
    old, new = bl["last_known_good"], bl["proposed"]

    header("1. WHAT WOULD EACH NEW ENTRY ACTUALLY MATCH?")
    added = [e for e in new["entries"] if e not in old["entries"]]
    print(f"  {new['version']} by {new['author']}: {len(added)} new entries. Checked against {len(good):,} known-good"
          f" and {len(bad)} known-bad URLs.\n")
    rejected = []
    for e in added:
        problems = check_entry(e, good, bad)
        hits_bad = sum(matches(e, x) for x in bad)
        verdict = "REJECT" if problems else "ok"
        if problems:
            rejected.append(e)
        print(f"  {e!r:32} known-bad hits {hits_bad:3}  {verdict}")
        for p in problems:
            print(f"  {'':32}   - {p}")
    print("\n  The syntax check alone would pass '/'. It is a perfectly valid path. Only the meaning check")
    print("  (what does it match on real traffic?) shows that it marks every page as dangerous.")

    header("2. WITHOUT THE CHECK: THE 2009 FAILURE MODE")
    for name, entries in (("v118 (last known good)", old["entries"]), ("v119 as proposed", new["entries"])):
        flagged = mean([any(matches(e, x) for e in entries) for x in good])
        print(f"  {name:24} known-good URLs marked dangerous: {flagged:6.1%}")
    safe = [e for e in new["entries"] if e not in rejected]
    flagged = mean([any(matches(e, x) for e in safe) for x in good])
    caught = mean([any(matches(e, x) for e in safe) for x in bad])
    print(f"  {'v119 minus rejected':24} known-good URLs marked dangerous: {flagged:6.1%}   known-bad caught: {caught:.0%}")

    header("3. THE SAME CHECKS FOR AI RULES")
    ai = cfg["ai_rules"]
    print(f"  {ai['proposed']['version']} by {ai['proposed']['author']}, compared with {ai['last_known_good']['version']}:")
    problems = check_ai_rules(ai["proposed"], ai["last_known_good"], cfg["judge_known_bad_scores"])
    for p in problems:
        print(f"    - {p}")
    print("\n  Each of these is one line in a config file and a different product: anyone can trigger a")
    print("  refund, the judge passes everything, and one safety topic quietly disappeared.")

    header("4. ROLL OUT GRADUALLY, KEEP THE LAST KNOWN GOOD")
    stages = [0.01, 0.10, 0.50, 1.00]
    base_rate = mean([any(matches(e, x) for e in old["entries"]) for x in good])
    new_rate = mean([any(matches(e, x) for e in new["entries"]) for x in good])
    print(f"  Say the meaning check was skipped and v119 goes out in stages {', '.join(f'{s:.0%}' for s in stages)}.")
    print("  Rule written before the rollout: if the share of results marked dangerous in the stage is more")
    print("  than 3x the last known good, revert to it automatically.\n")
    for s in stages:
        observed = new_rate
        print(f"    stage {s:4.0%}: dangerous-marked {observed:6.1%} vs {base_rate:.1%}  ->  "
              f"{'REVERT to ' + old['version'] if observed > 3 * max(base_rate, 0.001) else 'continue'}")
        if observed > 3 * max(base_rate, 0.001):
            print(f"    users who saw the bad list: {s:.0%} of traffic, for one stage, instead of everyone.")
            break
    print("\n  The last known good state is what makes a revert possible: a version you can return to in")
    print("  minutes, not a list someone has to reconstruct.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
