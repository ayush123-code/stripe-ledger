"""Week 3 worker bar. Duplicate delivery still one journal. Refunds are new rows."""

import json
from decimal import Decimal

import pytest
from sqlalchemy import text

from stripe_ledger.db import get_session
from stripe_ledger.queue import queue_url, reset_queue_client, send_stripe_event, sqs_client
from stripe_ledger.worker.app import handle, run_once

PAYMENT = {
    "id": "evt_pay",
    "type": "payment_intent.succeeded",
    "data": {"object": {"id": "pi_1", "amount_received": 1999}},
}
REFUND = {
    "id": "evt_refund",
    "type": "refund.created",
    "data": {"object": {"id": "re_1", "amount": 1999}},
}
SKIP = {
    "id": "evt_skip",
    "type": "customer.created",
    "data": {"object": {"id": "cus_1"}},
}


def drain() -> None:
    reset_queue_client()
    url = queue_url()
    client = sqs_client()
    while True:
        resp = client.receive_message(
            QueueUrl=url, MaxNumberOfMessages=10, WaitTimeSeconds=0, VisibilityTimeout=1
        )
        messages = resp.get("Messages", [])
        if not messages:
            break
        for msg in messages:
            client.delete_message(QueueUrl=url, ReceiptHandle=msg["ReceiptHandle"])


def queue_depth() -> tuple[int, int]:
    attrs = sqs_client().get_queue_attributes(
        QueueUrl=queue_url(),
        AttributeNames=[
            "ApproximateNumberOfMessages",
            "ApproximateNumberOfMessagesNotVisible",
        ],
    )["Attributes"]
    return (
        int(attrs["ApproximateNumberOfMessages"]),
        int(attrs["ApproximateNumberOfMessagesNotVisible"]),
    )


def rows(event_id: str):
    session = get_session()
    try:
        return session.execute(
            text(
                "SELECT account_id, debit, credit FROM entries "
                "WHERE event_id = :e ORDER BY id"
            ),
            {"e": event_id},
        ).all()
    finally:
        session.close()


def balances():
    session = get_session()
    try:
        return {
            account: debit - credit
            for account, debit, credit in session.execute(
                text(
                    "SELECT account_id, COALESCE(SUM(debit),0), COALESCE(SUM(credit),0) "
                    "FROM entries GROUP BY account_id"
                )
            )
        }
    finally:
        session.close()


@pytest.fixture(autouse=True)
def clean_queue():
    reset_queue_client()
    drain()
    yield
    drain()


def test_payment_posts_cash_and_revenue(session) -> None:
    handle(json.dumps(PAYMENT))
    posted = rows("evt_pay")
    assert posted == [
        ("cash", Decimal("19.99"), Decimal("0.00")),
        ("revenue", Decimal("0.00"), Decimal("19.99")),
    ]


def test_duplicate_delivery_posts_one_journal(session) -> None:
    send_stripe_event(PAYMENT)
    send_stripe_event(PAYMENT)
    run_once(wait_seconds=1)
    run_once(wait_seconds=0)
    assert len(rows("evt_pay")) == 2
    visible, hidden = queue_depth()
    assert visible == 0
    assert hidden == 0


def test_refund_is_new_rows_and_books_stay_balanced(session) -> None:
    handle(json.dumps(PAYMENT))
    handle(json.dumps(REFUND))
    assert len(rows("evt_pay")) == 2
    assert rows("evt_refund") == [
        ("revenue", Decimal("19.99"), Decimal("0.00")),
        ("cash", Decimal("0.00"), Decimal("19.99")),
    ]
    assert balances()["cash"] == Decimal("0.00")
    assert balances()["revenue"] == Decimal("0.00")


def test_unmapped_type_is_acked_and_writes_nothing(session) -> None:
    send_stripe_event(SKIP)
    run_once(wait_seconds=1)
    assert rows("evt_skip") == []
    visible, hidden = queue_depth()
    assert visible == 0
    assert hidden == 0


def test_failed_post_rolls_back_and_leaves_message(session, monkeypatch) -> None:
    def bad_lines(event: dict):
        from stripe_ledger.posting import Line

        amount = Decimal("10.00")
        return [Line("no_such_account", debit=amount), Line("revenue", credit=amount)]

    monkeypatch.setattr("stripe_ledger.worker.app.lines_for", bad_lines)
    send_stripe_event(PAYMENT)
    run_once(wait_seconds=1)
    assert rows("evt_pay") == []
    visible, hidden = queue_depth()
    assert visible + hidden == 1
