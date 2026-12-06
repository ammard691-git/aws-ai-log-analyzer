"""Demo 'order service' that logs a realistic mix of successes, warnings and errors.

It exists only to give the log analyzer something real to read. Some messages
deliberately contain FAKE secrets, emails and IPs so we can prove the analyzer
redacts them before anything is sent to Claude. None of them are real.
"""
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

ORDERS = [
    {"id": 101, "amount": 499.0, "customer_email": "priya@example.com"},
    {"id": 102, "amount": -20.0, "customer_email": "rahul@example.com"},
    {"id": 103, "amount": 1250.0},
    {"id": 104, "amount": 89.0, "customer_email": "neha@example.com"},
    {"id": 105, "amount": 300.0, "customer_email": "arjun@example.com"},
    {"id": 108, "amount": 75.0, "customer_email": "sara@example.com"},
]


def process_order(order):
    if order["amount"] <= 0:
        raise ValueError(f"Invalid amount {order['amount']} for order {order['id']}")
    if order["id"] % 4 == 0:
        raise TimeoutError("Payment gateway timed out after 5000 ms (gateway=payments.example.com)")
    if "customer_email" not in order:
        raise KeyError("customer_email")
    return "charged"


def handler(event, context):
    processed, failed = 0, 0
    logger.info("Starting batch of %d orders", len(ORDERS))

    for order in ORDERS:
        try:
            process_order(order)
            processed += 1
            logger.info("Order %s processed", order["id"])
        except Exception:
            failed += 1
            logger.exception("Failed to process order %s", order["id"])

    # Infrastructure-style problems, with FAKE sensitive data to test redaction
    logger.error("Database connection refused: host=10.0.3.17 port=5432 user=app password=hunter2")
    logger.warning("Retrying request for user rahul@example.com with token sk-test-abc123def456")
    logger.error("Cache write failed: Redis at 10.0.5.22:6379 returned OOM command not allowed")

    logger.info("Batch finished: %d processed, %d failed", processed, failed)
    return {"processed": processed, "failed": failed}
