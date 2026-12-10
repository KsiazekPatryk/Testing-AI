"""
four_agents_one_lockfile.py: four agents, one lockfile.

Run:  python four_agents_one_lockfile.py

Task: upgrade a monorepo from Node 20 to Node 22 and fix whatever breaks. A main agent delegates to
four helpers working in parallel:

  deps      updates package.json, .nvmrc and the lockfile for Node 22
  tests     fixes the tests and installs an older test dependency (rewrites the lockfile it read)
  ci        updates the CI images; the release image is templated from the .nvmrc it read
  security  reviews the lockfile it read

Every helper reports success. The final test passes on a warm local cache, and the main agent declares
the migration complete. But the helpers read and write shared files at different moments, so the
result depends on the order. This script runs the same team 200 times with different timings:

  1. naive: every helper reads, works, and writes back what it computed
  2. what the reports said vs what is in the repository
  3. the three questions from the post: did they notice shared writes? were writes serialized?
     did validation run on a clean repository with a cold cache?
  4. guarded: a write is accepted only if nothing the helper read has changed since; otherwise it
     re-reads and redoes the work. Plus a cold-cache validation before "done".
"""

from __future__ import annotations

import heapq
import random
import sys
from collections import Counter
from typing import Dict, List, Tuple

RUNS = 200
NODE_OLD, NODE_NEW = 20, 22
FILES = ["package.json", ".nvmrc", "package-lock.json", "ci/build.Dockerfile", "ci/test.Dockerfile",
         "ci/release.Dockerfile", "security-review.md"]


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def initial_repo() -> Dict[str, Dict]:
    repo = {f: {"v": 0} for f in FILES}
    repo["package.json"]["node"] = NODE_OLD
    repo[".nvmrc"]["node"] = NODE_OLD
    repo["package-lock.json"].update(resolved_for=NODE_OLD, pins=())
    for f in ("ci/build.Dockerfile", "ci/test.Dockerfile", "ci/release.Dockerfile"):
        repo[f]["node"] = NODE_OLD
    repo["security-review.md"].update(reviewed_lock_v=None)
    return repo


# Each helper: which files it reads, and what it writes given what it read.
def deps_work(seen):
    return {"package.json": {"node": NODE_NEW}, ".nvmrc": {"node": NODE_NEW},
            "package-lock.json": {"resolved_for": NODE_NEW, "pins": seen["package-lock.json"]["pins"]}}


def tests_work(seen):
    lock = seen["package-lock.json"]
    return {"package-lock.json": {"resolved_for": lock["resolved_for"],
                                  "pins": tuple(sorted(set(lock["pins"]) | {"jest-environment-node@29.6"}))}}


def ci_work(seen):
    return {"ci/build.Dockerfile": {"node": NODE_NEW}, "ci/test.Dockerfile": {"node": NODE_NEW},
            "ci/release.Dockerfile": {"node": seen[".nvmrc"]["node"]}}


def security_work(seen):
    return {"security-review.md": {"reviewed_lock_v": seen["package-lock.json"]["v"]}}


HELPERS = {
    "deps": (["package-lock.json"], deps_work),
    "tests": (["package-lock.json"], tests_work),
    "ci": ([".nvmrc"], ci_work),
    "security": (["package-lock.json"], security_work),
}
START_WINDOW = {"deps": (0, 0.5), "tests": (1, 14), "ci": (1, 14), "security": (10, 18)}   # when each helper starts reading
WAITS_FOR = {"deps": [], "tests": ["deps"], "ci": ["deps"], "security": ["tests"]}    # the serialized order


def run_team(rng: random.Random, guarded: bool) -> Tuple[Dict, Dict]:
    """Simulates one migration. Returns (final repo, log of what happened)."""
    repo = initial_repo()
    log = Counter()
    writers = Counter()
    events: List[Tuple[float, int, str, str]] = []
    seq = 0
    done = set()
    for name in HELPERS:
        if guarded and WAITS_FOR[name]:
            continue                                   # serialized: starts when its predecessors are done
        events.append((rng.uniform(*START_WINDOW[name]), seq, "read", name))
        seq += 1
    heapq.heapify(events)
    snapshots = {}
    while events:
        t, _, kind, name = heapq.heappop(events)
        reads, work = HELPERS[name]
        if kind == "read":
            snapshots[name] = {f: dict(repo[f]) for f in FILES}
            heapq.heappush(events, (t + rng.uniform(1, 4), seq, "write", name))
            seq += 1
            continue
        seen = snapshots[name]
        if guarded and any(repo[f]["v"] != seen[f]["v"] for f in reads):
            log["conflicts detected"] += 1
            snapshots[name] = {f: dict(repo[f]) for f in FILES}           # re-read, redo the work
            heapq.heappush(events, (t + rng.uniform(1, 3), seq, "write", name))
            seq += 1
            continue
        for f, content in work(seen).items():
            if writers[f] and not guarded:
                log["same-file writes, unnoticed"] += 1
            writers[f] += 1
            repo[f] = dict(repo[f], **content, v=repo[f]["v"] + 1)
        done.add(name)
        if guarded:
            for nxt, before in WAITS_FOR.items():
                if nxt not in done and before and all(b in done for b in before) \
                        and not any(e[3] == nxt for e in events):
                    log["waited for a predecessor"] += 1
                    heapq.heappush(events, (t + rng.uniform(0, 1), seq, "read", nxt))
                    seq += 1
    return repo, log


def cold_validation(repo) -> List[str]:
    """A clean checkout with an empty cache: what would `npm ci` and the CI images actually do?"""
    problems = []
    node = repo["package.json"]["node"]
    lock = repo["package-lock.json"]
    if lock["resolved_for"] != node:
        problems.append(f"dirty lockfile: resolved for Node {lock['resolved_for']}, package.json says {node}")
    if "jest-environment-node@29.6" not in lock["pins"]:
        problems.append("the test fix is missing from the lockfile")
    for f in ("ci/build.Dockerfile", "ci/test.Dockerfile", "ci/release.Dockerfile"):
        if repo[f]["node"] != node:
            problems.append(f"{f} silently back on Node {repo[f]['node']}")
    if repo["security-review.md"]["reviewed_lock_v"] != lock["v"]:
        problems.append("the security review covers a lockfile that is not the one shipping")
    return problems


def diff(repo) -> List[str]:
    lines = []
    for f in FILES:
        if repo[f]["v"]:
            lines.append(f"M {f}")
    return lines


def simulate(guarded: bool):
    rng = random.Random(15 if not guarded else 16)
    outcomes, logs, examples = Counter(), Counter(), {}
    for _ in range(RUNS):
        repo, log = run_team(rng, guarded)
        logs.update(log)
        problems = cold_validation(repo)
        outcomes["clean"] += not problems
        for p in problems:
            outcomes[p.split(":")[0] if p.startswith("dirty") else p] += 1
        examples.setdefault(bool(problems), (repo, problems))
    return outcomes, logs, examples


def main() -> None:
    header("1. NAIVE: FOUR HELPERS, SHARED FILES, NO COORDINATION")
    outcomes, logs, examples = simulate(guarded=False)
    print(f"  {RUNS} runs of the same team with different timings.\n")
    print(f"    every helper reported success            {RUNS}/{RUNS}")
    print(f"    final test on the warm local cache passed {RUNS}/{RUNS}")
    print(f"    main agent declared the migration done    {RUNS}/{RUNS}")
    print(f"    clean checkout, cold cache: actually done {outcomes['clean']}/{RUNS}")
    print("\n  What the cold validation found (a run can have several):")
    for k, v in outcomes.most_common():
        if k != "clean":
            print(f"    {v:4}  {k}")

    header("2. THE DIFF LOOKS REASONABLE EVERY TIME")
    for bad, label in ((False, "a run that is fine"), (True, "a run that is broken")):
        if bad not in examples:
            continue
        repo, problems = examples[bad]
        print(f"  {label}:  " + "   ".join(diff(repo)))
        for p in problems:
            print(f"      cold validation: {p}")
    print("  Same files changed, same shape of diff. The failure is in coordination, ordering and")
    print("  shared state, not in any single helper's work.")

    header("3. THE THREE QUESTIONS")
    print(f"  Did the agents notice they were writing the same files?   no: {logs['same-file writes, unnoticed']}"
          f" overlapping writes in {RUNS} runs, 0 noticed")
    print("  Were the writes serialized?                               no: last writer wins")
    print("  Did validation pass on a clean repository, cold cache?     never ran: the warm cache hid it")

    header("4. GUARDED: SERIALIZE SHARED WRITES, CHECK BEFORE WRITING, VALIDATE COLD")
    outcomes, logs, _ = simulate(guarded=True)
    print("  deps goes first; tests and ci start after deps has written; security reviews after tests.")
    print("  A write is accepted only if nothing the helper read has changed since; otherwise it re-reads.")
    print("  Before 'done': a clean checkout and a cold cache.\n")
    print(f"    helpers that waited for a predecessor     {logs['waited for a predecessor']}")
    print(f"    conflicts detected and redone             {logs['conflicts detected']}")
    print(f"    clean checkout, cold cache: actually done {outcomes['clean']}/{RUNS}")
    print("  The price is less parallel work. Decide that trade-off on purpose; do not discover the")
    print("  alternative in production.")
    print("\n  Evaluate the team as one trajectory: who read what, when, and what was true at the end.")
    print("  A collection of individually successful calls is not a successful migration.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
