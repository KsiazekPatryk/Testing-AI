"""
burden_of_proof.py: escalation is not a button. The lesson from Challenger.

Run:  python burden_of_proof.py

People in a review do not guarantee safety. Before the Challenger launch, engineers at Morton
Thiokol raised concerns about the O-ring seals in low temperatures. The Rogers Commission found that
the decision process had reversed the burden of proof: instead of requiring evidence that the launch
was safe, it effectively required evidence that it was unsafe.

Escalation is a system that makes sure a real concern reaches people with the authority to stop a
release. When a model, a judge, a reviewer or a safety owner says "I don't know" or "I need more
evidence", the process must keep that, not average it out, call it nitpicking, or bury it under a
deadline. Here, the same review (data/release_review.json) goes through two processes:

  1. the signals, as they arrived
  2. process A, hope: turn the signals into a score, average, compare with a threshold
  3. the burden of proof, asked both ways
  4. process B, a mechanism: stop conditions, a second reader, recorded dissent, halt without a fight
"""

from __future__ import annotations

import sys
from pathlib import Path

from agentkit import load_json, mean

HERE = Path(__file__).parent
SCORE = {"go": 1.0, "unknown": 0.5, "concern": 0.3}     # what a scoring process quietly does with doubt
THRESHOLD = 0.75


def header(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


def process_b(review):
    """Returns (verdict, list of (stop condition id, signal, what would lift it))."""
    halts = []
    lift = review["evidence_that_would_lift"]
    for s in review["signals"]:
        if s["verdict"] == "concern" and s.get("irreversible"):
            halts.append(("S1, S3" if "second reader" in s["source"] else "S1", s, lift.get(s["about"], "?")))
        elif s["verdict"] == "unknown":
            halts.append(("S2", s, lift.get(s["about"], "?")))
    return ("HALT" if halts else "GO"), halts


def main() -> None:
    review = load_json(HERE / "data" / "release_review.json")

    header("1. THE SIGNALS")
    print(f"  {review['release']}  (deadline: {review['deadline']})\n")
    for s in review["signals"]:
        print(f"  {s['verdict']:8} {s['source']:28} {s['detail']}")

    header("2. PROCESS A, HOPE: SCORE, AVERAGE, THRESHOLD")
    scores = [SCORE[s["verdict"]] for s in review["signals"]]
    avg = mean(scores)
    print("  go = 1.0, unknown = 0.5, concern = 0.3 (nobody wrote this down; it is what averaging does)")
    print(f"  average {avg:.2f}, threshold {THRESHOLD:.2f}  ->  {'GO' if avg >= THRESHOLD else 'NO-GO'}")
    print(f"  majority: {sum(s['verdict'] == 'go' for s in review['signals'])} of {len(review['signals'])} signals say go")
    print("\n  Two 'I don't know's became half a vote each. The duplicate refund became 0.3 of a vote,")
    print("  outweighed by four green dashboards. With Friday close, the review moves on.")

    header("3. THE BURDEN OF PROOF, ASKED BOTH WAYS")
    unproven = [s for s in review["signals"] if s["verdict"] != "go"]
    print("  'Is there evidence that it is UNSAFE?'")
    print("    A single duplicate in staging and two 'I don't know's. No incident in production.")
    print("    -> not proven unsafe -> launch.")
    print("  'Is there evidence that it is SAFE?'")
    for s in unproven:
        print(f"    {s['about']}: {s['detail']}")
    print("    -> not shown safe for these three -> do not launch them.")
    print("\n  The data is identical. Only the question changed. The Rogers Commission's finding was that")
    print("  the launch process had quietly switched from the second question to the first.")

    header("4. PROCESS B, A MECHANISM")
    for c in review["stop_conditions"]:
        print(f"  {c['id']}  {c['rule']}")
    verdict, halts = process_b(review)
    print(f"\n  verdict: {verdict}")
    print("  recorded dissent (S4), each with the evidence that would lift it and an owner:")
    for cid, s, lift in halts:
        print(f"    [{cid}] {s['source']}: {s['about']}")
        print(f"         lift when: {lift['evidence']}  (owner: {lift['owner']})")
    print("\n  A HALT here is not 'never'. Once the refund tool has an idempotency key, a smaller release")
    print("  (refunds up to 1,000 PLN, voucher orders to a person) can go; the rest when its evidence exists.")
    print("  Nobody had to win an argument against the deadline to get there: the conditions were")
    print("  agreed before it.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
