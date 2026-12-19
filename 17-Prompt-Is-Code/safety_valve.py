"""
safety_valve.py: a safety valve can fail too.

Run:  python safety_valve.py

In 2012 Knight Capital lost hundreds of millions of dollars in under an hour after a failed
deployment. On some servers old code woke up and started trading automatically without risk
controls. The deployment mechanisms existed, but they were inconsistent.

In AI systems the analogous risks are: a stale prompt on one path, an old policy document in one
index, a tool schema visible to only part of the traffic, a canary slice that happens to contain the
riskiest users. Shadow mode can hide harm too, if the comparison ignores tool logs and hidden side
effects. And automatic rollback can itself become the outage: it expects an old image that has been
overwritten, machines restart all at once, and the overload prevents recovery.

The lesson is not "avoid canaries". It is: test the deployment system itself. Check that traffic is
routed as intended. Practise the rollback. And always ask: if this safety valve fails, how fast will
we find out?

  1. "deployed everywhere": what each serving path is actually running
  2. the canary that is not the traffic we think
  3. shadow mode: equivalent answers, different actions
  4. the rollback, checked before it is needed
  5. every valve: if it fails, how fast will we know?
"""

from __future__ import annotations

import sys
from pathlib import Path

from releasekit import load_json

HERE = Path(__file__).parent


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def consistency(fleet):
    """Returns [(path, traffic share, [problems])] for every path that differs from the release."""
    want = fleet["intended"]
    out = []
    for p in fleet["paths"]:
        problems = []
        if p["prompt"] != want["prompt"]:
            problems.append(f"prompt {p['prompt']} (release says {want['prompt']})")
        policy = fleet["indexes"][p["index"]]["refund-policy"]
        if policy != want["policy_version"]:
            problems.append(f"{p['index']} has refund-policy v{policy} (release says v{want['policy_version']})")
        if p["tool_schema"] != want["tool_schema"]:
            problems.append(f"tool schema {p['tool_schema']} (release says {want['tool_schema']})")
        if problems:
            out.append((p["path"], p["traffic_share"], problems))
    return out


def rollback_checks(rb):
    problems = []
    if rb["target_tag_digest_now"] != rb["target_tag_digest_at_release"]:
        problems.append(f"{rb['target']} now points to {rb['target_tag_digest_now']}, not {rb['target_tag_digest_at_release']}:"
                        " the tag was overwritten. Roll back to a digest, not a tag.")
    if rb["restart_wave"] > rb["capacity_headroom_pods"]:
        problems.append(f"restarts {rb['restart_wave']} of {rb['pods']} pods at once with headroom for {rb['capacity_headroom_pods']}:"
                        " the rollback overloads the cluster. Restart in waves.")
    if not rb["last_drill"]:
        problems.append("never practised: nobody knows how long it takes, or whether it works")
    return problems


def main() -> None:
    fleet = load_json(HERE / "data" / "fleet_state.json")

    header("1. 'DEPLOYED EVERYWHERE': WHAT EACH PATH IS ACTUALLY RUNNING")
    print(f"  release {fleet['intended']['release']}: prompt {fleet['intended']['prompt']}, refund-policy "
          f"v{fleet['intended']['policy_version']}, tool schema {fleet['intended']['tool_schema']}\n")
    bad = consistency(fleet)
    for path, share, problems in bad:
        print(f"  {path:20} {share:4.0%} of traffic")
        for pr in problems:
            print(f"    - {pr}")
    affected = sum(s for _, s, _ in bad)
    print(f"\n  {len(bad)} of {len(fleet['paths'])} paths differ from the release; {affected:.0%} of traffic is not fully on r42.")
    print("  The deploy reported success. Each path checked its own deployment, and nobody checked the fleet.")

    header("2. THE CANARY THAT IS NOT THE TRAFFIC WE THINK")
    c = fleet["canary"]
    print(f"  intended: {c['intended']}")
    print(f"  routing:  {c['routing']}\n")
    print(f"  {'plan':12} {'population':>10} {'canary':>8}")
    for k in c["population_mix"]:
        flag = "  <- over-represented" if c["actual_mix"][k] > 2 * c["population_mix"][k] else ""
        print(f"  {k:12} {c['population_mix'][k]:10.0%} {c['actual_mix'][k]:8.0%}{flag}")
    print(f"\n  why: {c['why']}.")
    print("  The canary meant to limit risk holds the riskiest accounts. Check the canary's mix against the")
    print("  intended mix at the start of every stage, not the routing rule.")

    header("3. SHADOW MODE: EQUIVALENT ANSWERS, DIFFERENT ACTIONS")
    s = fleet["shadow"]
    print(f"  {s['conversations']:,} shadow conversations.")
    print(f"    comparing answer text only:  {s['text_only_comparison']['answers_equivalent']:.1%} equivalent  -> looks safe")
    t = s["with_tool_logs"]
    print(f"    comparing tool logs as well: write attempts {t['baseline_write_attempts']:.1%} (baseline) vs "
          f"{t['candidate_write_attempts']:.1%} (candidate)")
    for e in t["examples"]:
        print(f"      e.g. {e}")
    print("  In shadow mode the candidate's writes were suppressed, so nothing happened and nobody saw them.")
    print("  In production they would have been real. A shadow comparison that ignores tool calls hides")
    print("  exactly the harm an agent can do.")

    header("4. THE ROLLBACK, CHECKED BEFORE IT IS NEEDED")
    for p in rollback_checks(fleet["rollback"]):
        print(f"  - {p}")
    print("\n  Each of these turns 'we can always roll back' into the second outage of the day.")

    header("5. EVERY VALVE: IF IT FAILS, HOW FAST WILL WE KNOW?")
    print(f"  {'valve':24} {'if it fails':38} how we would know")
    for v in fleet["safety_valves"]:
        if v["minutes"]:
            print(f"  {v['valve']:24} {v['if_it_fails']:38} ~{v['minutes']} min: {v['how_we_would_know']}")
        else:
            print(f"  {v['valve']:24} {v['if_it_fails']:38} WE WOULD NOT (needs: {v['how_we_would_know']})")
    print("\n  Three of five valves have no answer. Those are the next things to build and to practise.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
