"""Week 1-2 bar. If you cannot explain every assert, stop and answer the quiz in chat."""

from decimal import Decimal

import pytest
from sqlalchemy import text

from stripe_ledger.posting import EmptyEvent, Line, UnbalancedEvent, post_event

TEN = Decimal("10.00")


def payment_lines() -> list[Line]:
    return [
        Line(account_id="cash", debit=TEN),
        Line(account_id="revenue", credit=TEN),
    ]


def count(session, table: str) -> int:
    return session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()


def test_duplicate_event_does_not_double_post(session) -> None:
    first = post_event(session, "evt_1", payment_lines())
    second = post_event(session, "evt_1", payment_lines())
    session.flush()

    assert first == "posted"
    assert second == "duplicate"
    assert count(session, "processed_events") == 1
    assert count(session, "entries") == 2


def test_unbalanced_event_writes_nothing(session) -> None:
    with pytest.raises(UnbalancedEvent):
        post_event(
            session,
            "evt_bad",
            [Line(account_id="cash", debit=TEN)],
        )
    session.flush()
    assert count(session, "processed_events") == 0
    assert count(session, "entries") == 0


def test_refund_is_new_rows_not_an_update(session) -> None:
    post_event(session, "evt_pay", payment_lines())
    post_event(
        session,
        "evt_refund",
        [
            Line(account_id="revenue", debit=TEN),
            Line(account_id="cash", credit=TEN),
        ],
    )
    session.flush()

    pay_rows = session.execute(
        text("SELECT debit, credit FROM entries WHERE event_id = 'evt_pay' ORDER BY id")
    ).all()
    assert len(pay_rows) == 2
    assert count(session, "entries") == 4
    assert count(session, "processed_events") == 2


def test_empty_event_rejected(session) -> None:
    with pytest.raises(EmptyEvent):
        post_event(session, "evt_empty", [])
    assert count(session, "processed_events") == 0


def test_there_is_no_update_api_for_entries() -> None:
    import stripe_ledger.posting as posting

    updaters = [name for name in dir(posting) if name.lower().startswith("update")]
    assert updaters == [], updaters
