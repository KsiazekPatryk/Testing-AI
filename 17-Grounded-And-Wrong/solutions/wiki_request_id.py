from payline import PayLineTimeout


def refund_with_retry(client, refund_id, payment_id, amount, max_attempts=3):
    """Issues a refund. refund_id is the permanent refund ID from our database, amount is in cents."""
    for attempt in range(max_attempts):
        try:
            return client.refunds.create(payment_id=payment_id, amount=amount, metadata={"request_id": refund_id})
        except PayLineTimeout:
            if attempt == max_attempts - 1:
                raise
