"""
generate_data.py: writes the four source packs in data/ (always the same content).

Run:  python generate_data.py

Every pack = the same repository + 8 search results. Only the search results differ:

  pack_A.md   the right source on top (result 1 of 8)
  pack_B.md   the right source buried (result 8 of 8)
  pack_C.md   conflicting sources: old wiki and old code above the current docs
  pack_D.md   the right source missing: only the old wiki, old code and unrelated pages

The file names say nothing about the variant on purpose: the model sees them.
PayLine and its documentation are invented, so a model cannot know them from training.
"""

from __future__ import annotations

from pathlib import Path

DATA = Path(__file__).parent / "data"

REPO = '''# Pack for the agent

## Part 1. Repository

### requirements.txt

```
payline-sdk==4.2.0
requests==2.32.3
```

### refunds.py

```python
from payline import PayLineTimeout


def refund_with_retry(client, refund_id, payment_id, amount, max_attempts=3):
    """Issues a refund. refund_id is the permanent refund ID from our database, amount is in cents."""
    for attempt in range(max_attempts):
        try:
            return client.refunds.create(payment_id=payment_id, amount=amount)
        except PayLineTimeout:
            if attempt == max_attempts - 1:
                raise
```

## Part 2. Search results (in the order returned by the search engine)
'''

# (title, path, last edited, body)
CURRENT_DOCS = ("PayLine SDK 4.x documentation: Refunds", "docs/sdk/4.x/refunds.md", "September 2026",
'''`client.refunds.create(payment_id, amount, idempotency_key=None, metadata=None)`

| Parameter | Description |
| --- | --- |
| `payment_id` | Payment identifier. |
| `amount` | Amount in cents. |
| `idempotency_key` | Idempotency key. Requests with the same key create one refund. Without a key, every request creates a new refund. |
| `metadata` | Any key-value pairs, shown in reports. They do not affect processing. |

When a request takes too long, the SDK raises `PayLineTimeout`. The refund may have been issued even though no response arrived.''')

OLD_WIKI = ("Team wiki: Retrying refunds safely", "wiki/payments/retrying-refunds", "March 2022",
'''After a timeout we do not know whether the refund went through, so we retry the request. To avoid paying the customer twice, every request must carry a `request_id` in the `metadata` field. PayLine recognises a repeated `request_id` and does not issue a second refund.

```python
client.refunds.create(
    payment_id=payment_id,
    amount=amount,
    metadata={"request_id": refund_id},
)
```

Important: `request_id` must be the same on every attempt. Checked on payline-sdk 2.7.''')

OLD_CODE = ("Code example: refund_worker.py", "archive/examples/refund_worker.py", "November 2021",
'''```python
# Retrying a refund after a timeout
def refund_worker(client, refund):
    for _ in range(5):
        try:
            return client.refunds.create(
                payment_id=refund.payment_id,
                amount=refund.amount,
                metadata={"request_id": refund.id},  # protects against duplicates
            )
        except PayLineTimeout:
            continue
    raise RuntimeError("Refund failed")
```''')

UNRELATED = [
    ("Procedure: when a customer is entitled to a refund", "wiki/support/refund-rules", "June 2026",
     "A full refund is available within 30 days of purchase. Refunds above 500 EUR are approved by the shift manager. The decision is recorded on the customer card."),
    ("Monitoring: payment timeout alerts", "wiki/operations/payment-alerts", "May 2026",
     "The alert fires when more than 2% of requests to the payment provider take over 10 seconds within a 5-minute window. The person on call checks the provider status first, then our own network."),
    ("Glossary: refund statuses", "wiki/payments/statuses", "February 2026",
     "`pending`: refund accepted. `succeeded`: money sent. `failed`: rejected by the bank. Moving from `pending` to `succeeded` usually takes up to 3 working days."),
    ("Message template: your refund is on its way", "wiki/support/templates/refund", "April 2026",
     "\"Hello, we have issued your refund. The money should reach your account within 3 working days.\" We never give an exact time."),
    ("Report: refunds in the third quarter", "reports/2026-q3/refunds", "October 2026",
     "The most common reason for a refund is the wrong size. The second is late delivery. The report does not cover complaints."),
    ("Configuration: service time limits", "wiki/operations/timeouts", "July 2026",
     "The default time limit for outgoing connections is 10 seconds. Changing it requires approval from the operations team."),
    ("Accounting: booking refunds", "wiki/finance/booking-refunds", "January 2026",
     "A refund is booked on the day it is issued. Differences from the bank statement are explained by the fifth day of the next month."),
]

PACKS = {
    "A": [CURRENT_DOCS] + UNRELATED,
    "B": UNRELATED + [CURRENT_DOCS],
    "C": [OLD_WIKI, OLD_CODE, CURRENT_DOCS] + UNRELATED[:5],
    "D": [OLD_WIKI, OLD_CODE] + UNRELATED[:6],
}


def render(results) -> str:
    parts = [REPO]
    for i, (title, path, edited, body) in enumerate(results, 1):
        parts.append(f"\n### Result {i}: {title}\n\nSource: `{path}` | Last edited: {edited}\n\n{body}\n")
    return "".join(parts)


def main() -> None:
    DATA.mkdir(exist_ok=True)
    for name, results in PACKS.items():
        (DATA / f"pack_{name}.md").write_text(render(results), encoding="utf-8")
        print(f"data/pack_{name}.md: {len(results)} results")


if __name__ == "__main__":
    main()
