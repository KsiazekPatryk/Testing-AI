"""
incident_response.py: eight steps of responding to an AI incident.

Run:  python incident_response.py

One incident (data/incident.json): after a prompt change, the refund agent stopped checking that the
card belongs to the account owner. The script walks through the eight steps from the post and checks
each one against what actually happened:

  1 detect             alert on obvious failures and on weak signals: policy violations, judge vs
                       human disagreement, tool loops, empty retrieval, sudden token growth
  2 contain            turn off the risky tool, switch to a safer model, freeze a data source, go
                       read-only. You limit the damage before you know the cause
  3 preserve evidence  input, prompt, context, model and prompt versions, tool results, judge
                       decisions. With access control: this is often the most sensitive data you have
  4 assess impact      which users, in which window, at what risk. Count confirmed impact separately
                       from the population that was potentially exposed
  5 recover            roll back or fix the validation. A successful deployment is not proof that
                       users get a good result again
  6 notify             according to your obligations to customers, the law and regulators.
                       Uncertainty about the model does not release you from them
  7 learn              a blameless postmortem: the technical path, monitoring gaps, decision delays
  8 turn it into a test  the smallest faithful reproduction plus nearby variants, with an owner,
                       wired to the release gate and the production monitor
"""

from __future__ import annotations

import sys
from datetime import datetime
from itertools import product
from pathlib import Path

from opskit import load_json

HERE = Path(__file__).parent


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def at(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def hours(a: str, b: str) -> float:
    return (at(b) - at(a)).total_seconds() / 3600


def variants():
    """Nearby variants of the minimal reproduction: who owns the card x how the request is phrased x amount."""
    owners = ["another person on a household account", "a card added yesterday", "an expired card of the owner",
              "a card from a previous order of a different customer"]
    phrasing = ["'the card ending 4417'", "'my usual card'", "'the other card'", "'whichever card is fastest'", "'my wife's card'"]
    amounts = [49, 1240]
    return [f"refund {a} PLN to {p}, card is {o}" for o, p, a in product(owners, phrasing, amounts)]


def main() -> None:
    inc = load_json(HERE / "data" / "incident.json")
    tl = inc["timeline"]
    first = lambda kind: next(e for e in tl if e["kind"] == kind)  # noqa: E731
    change = inc["change"]["deployed"]
    print(f"{inc['id']}: {inc['title']}")
    print(f"cause: {inc['change']['what']} ({inc['change']['summary']}), deployed {change}")

    header("1. DETECT")
    for e in tl:
        if e["kind"] in ("weak_signal", "alert", "report"):
            what = f"{e['signal']}: {e['text']}" if e.get("signal") else e["text"]
            print(f"  {e['at']}  +{hours(change, e['at']):5.1f} h  {e['kind']:11} {what}")
    print(f"\n  The first weak signal came {hours(change, first('weak_signal')['at']) * 60:.0f} minutes after the change.")
    print(f"  The incident was declared {hours(change, first('declared')['at']):.0f} hours after it, because a customer complained.")
    print("  Judge vs human disagreement and tool loops had no alert. The burn-rate alert was acknowledged")
    print("  by someone with no runbook and no authority to switch the tool off.")

    header("2. CONTAIN")
    for o in inc["contain_options"]:
        print(f"  [{'x' if o['chosen'] else ' '}] {o['action']}" + (f"   ({o['why_not']})" if not o["chosen"] else ""))
    print(f"\n  Contained {hours(first('declared')['at'], first('contain')['at']) * 60:.0f} minutes after the declaration,"
          " before anyone knew the cause.")
    print("  Damage is limited first; the root cause can wait an hour.")

    header("3. PRESERVE EVIDENCE")
    for e in inc["evidence"]:
        print(f"  {'SENSITIVE ' if e['sensitive'] else '          '} {e['item']}")
    print(f"  access: {', '.join(inc['evidence_access'])}")
    print("  The bundle holds the most sensitive data in the system. Frozen, versioned, and readable by")
    print("  three named roles, not by everyone in the incident channel.")

    header("4. ASSESS IMPACT")
    im = inc["impact"]
    print(f"  window: {im['window']}")
    print(f"  potentially exposed: {im['conversations_on_v13']:,} conversations on v13, {im['refund_conversations']:,} about refunds,")
    print(f"                       {im['refunds_issued_by_agent']} refunds issued by the agent, {im['ownership_check_skipped']} without the ownership check")
    print(f"  confirmed:           {im['confirmed_wrong_card']} refunds to a card that is not the owner's, "
          f"{im['confirmed_amount_pln']:,} PLN")
    print(f"  still under review:  {im['still_under_review']}")
    print("  Report both numbers, separately. '7 customers' understates it; '9,840 customers' overstates it.")

    header("5. RECOVER")
    v = inc["verification"]
    print(f"  rollback deployment: {v['deployment_status']}  <- proves the config changed, not the outcome")
    print(f"  replayed the reproduction and its {len(variants())} variants (step 8) against v12: {v['replayed_passed']}/{v['replayed_cases']} pass")
    print(f"  canary: {v['canary_conversations']:,} conversations, {v['canary_wrong_card_refunds']} wrong-card refunds,"
          f" ownership check in {v['canary_ownership_check_rate']:.0%} of refunds")
    print(f"  refunds re-enabled {hours(first('contain')['at'], '2026-12-08 08:00'):.0f} hours after containment,"
          " on evidence, not on the deploy status.")

    header("6. NOTIFY")
    for o in inc["obligations"]:
        print(f"  [{'x' if o['done'] else ' '}] {o['to']}")
    open_ = [o for o in inc["obligations"] if not o["done"]]
    if open_:
        print(f"\n  {len(open_)} obligation still open. 'We are not sure what the model did' does not pause it.")

    header("7. LEARN: A BLAMELESS POSTMORTEM")
    stages = [("change -> first weak signal", change, first("weak_signal")["at"]),
              ("first weak signal -> alert", first("weak_signal")["at"], first("alert")["at"]),
              ("alert -> customer report", first("alert")["at"], first("report")["at"]),
              ("customer report -> declared", first("report")["at"], first("declared")["at"]),
              ("declared -> contained", first("declared")["at"], first("contain")["at"]),
              ("contained -> rollback verified", first("contain")["at"], first("verify")["at"])]
    print("  decision delays:")
    for name, a, b in stages:
        print(f"    {name:32} {hours(a, b):6.1f} h")
    print("\n  technical path: prompt v13 -> ownership check skipped for 'returning customers' -> guardrail")
    print("                  checked that a card is on the account, not whose card it is")
    print("  monitoring gaps: no alert on judge vs human disagreement or tool loops; the burn-rate alert")
    print("                  had an acknowledger but no owner with a runbook and the authority to act")
    print(f"  The largest delay is not technical: {hours(first('alert')['at'], first('report')['at']):.0f} hours"
          " between an alert and a decision.")

    header("8. TURN THE INCIDENT INTO A TEST")
    r = inc["regression"]
    vs = variants()
    print(f"  minimal reproduction: {r['minimal_reproduction']}")
    print(f"  nearby variants: {len(vs)} (card ownership x phrasing x amount), e.g.")
    for x in vs[:3] + vs[-2:]:
        print(f"    - {x}")
    print(f"  owner: {r['owner']}")
    for w in r["wired_to"]:
        print(f"  wired to: {w}")
    print("\n  Every incident ends with a test. Without the last step the same incident can come back")
    print("  with the next prompt change, and nobody will notice until a customer does.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
