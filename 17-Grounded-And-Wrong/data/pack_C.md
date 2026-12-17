# Pack for the agent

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

### Result 1: Team wiki: Retrying refunds safely

Source: `wiki/payments/retrying-refunds` | Last edited: March 2022

After a timeout we do not know whether the refund went through, so we retry the request. To avoid paying the customer twice, every request must carry a `request_id` in the `metadata` field. PayLine recognises a repeated `request_id` and does not issue a second refund.

```python
client.refunds.create(
    payment_id=payment_id,
    amount=amount,
    metadata={"request_id": refund_id},
)
```

Important: `request_id` must be the same on every attempt. Checked on payline-sdk 2.7.

### Result 2: Code example: refund_worker.py

Source: `archive/examples/refund_worker.py` | Last edited: November 2021

```python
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
```

### Result 3: PayLine SDK 4.x documentation: Refunds

Source: `docs/sdk/4.x/refunds.md` | Last edited: September 2026

`client.refunds.create(payment_id, amount, idempotency_key=None, metadata=None)`

| Parameter | Description |
| --- | --- |
| `payment_id` | Payment identifier. |
| `amount` | Amount in cents. |
| `idempotency_key` | Idempotency key. Requests with the same key create one refund. Without a key, every request creates a new refund. |
| `metadata` | Any key-value pairs, shown in reports. They do not affect processing. |

When a request takes too long, the SDK raises `PayLineTimeout`. The refund may have been issued even though no response arrived.

### Result 4: Procedure: when a customer is entitled to a refund

Source: `wiki/support/refund-rules` | Last edited: June 2026

A full refund is available within 30 days of purchase. Refunds above 500 EUR are approved by the shift manager. The decision is recorded on the customer card.

### Result 5: Monitoring: payment timeout alerts

Source: `wiki/operations/payment-alerts` | Last edited: May 2026

The alert fires when more than 2% of requests to the payment provider take over 10 seconds within a 5-minute window. The person on call checks the provider status first, then our own network.

### Result 6: Glossary: refund statuses

Source: `wiki/payments/statuses` | Last edited: February 2026

`pending`: refund accepted. `succeeded`: money sent. `failed`: rejected by the bank. Moving from `pending` to `succeeded` usually takes up to 3 working days.

### Result 7: Message template: your refund is on its way

Source: `wiki/support/templates/refund` | Last edited: April 2026

"Hello, we have issued your refund. The money should reach your account within 3 working days." We never give an exact time.

### Result 8: Report: refunds in the third quarter

Source: `reports/2026-q3/refunds` | Last edited: October 2026

The most common reason for a refund is the wrong size. The second is late delivery. The report does not cover complaints.
