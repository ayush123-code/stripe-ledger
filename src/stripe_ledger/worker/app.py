import json
import logging
import signal
import time
from decimal import Decimal

from botocore.exceptions import BotoCoreError, ClientError

from stripe_ledger.db import SessionLocal, apply_schema
from stripe_ledger.posting import Line, post_event
from stripe_ledger.queue import queue_url, sqs_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("worker")

WAIT_SECONDS = 20
BATCH_SIZE = 10
RECEIVE_ERROR_BACKOFF_SECONDS = 5

_stopping = False


def _request_stop(signum, _frame) -> None:
    global _stopping
    log.info("signal %s: finishing current batch, then exiting", signum)
    _stopping = True


def lines_for(event: dict) -> list[Line] | None:
    """Ledger lines for a Stripe event, or None if this type does not move money."""
    if event["type"] == "payment_intent.succeeded":
        cents = event["data"]["object"]["amount_received"]
        amount = Decimal(cents) / 100
        return [Line("cash", debit=amount), Line("revenue", credit=amount)]
    if event["type"] == "refund.created":
        cents = event["data"]["object"]["amount"]
        amount = Decimal(cents) / 100
        return [Line("revenue", debit=amount), Line("cash", credit=amount)]
    if event["type"] == "refund.failed":
        cents = event["data"]["object"]["amount"]
        amount = Decimal(cents) / 100
        return [Line("cash", debit=amount), Line("revenue", credit=amount)]
    return None


def handle(body: str) -> None:
    """Process one message body. Returning normally means safe to delete from SQS."""
    event = json.loads(body)
    event_id, event_type = event["id"], event["type"]

    lines = lines_for(event)
    if lines is None:
        log.info("skip %s %s: no ledger mapping", event_id, event_type)
        return

    with SessionLocal() as session, session.begin():
        result = post_event(session, event_id, lines)
    log.info("%s %s %s", result, event_id, event_type)


def run_once(wait_seconds: int = WAIT_SECONDS) -> None:
    client = sqs_client()
    url = queue_url()
    response = client.receive_message(
        QueueUrl=url,
        MaxNumberOfMessages=BATCH_SIZE,
        WaitTimeSeconds=wait_seconds,
    )
    for message in response.get("Messages", []):
        try:
            handle(message["Body"])
        except Exception:
            log.exception("left on queue for retry: message %s", message["MessageId"])
            continue
        client.delete_message(QueueUrl=url, ReceiptHandle=message["ReceiptHandle"])


def main() -> None:
    signal.signal(signal.SIGINT, _request_stop)
    signal.signal(signal.SIGTERM, _request_stop)
    apply_schema()
    log.info("worker polling SQS")
    while not _stopping:
        try:
            run_once()
        except (BotoCoreError, ClientError):
            log.exception("sqs receive failed; retrying in %ss", RECEIVE_ERROR_BACKOFF_SECONDS)
            time.sleep(RECEIVE_ERROR_BACKOFF_SECONDS)
    log.info("worker stopped")
