from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, Sequence

from sqlalchemy import text
from sqlalchemy.orm import Session

ZERO = Decimal("0.00")


class UnbalancedEvent(ValueError):
    """Debits do not equal credits — refused before any row is written."""


class EmptyEvent(ValueError):
    """No lines, or all zeros."""


@dataclass(frozen=True)
class Line:
    account_id: str
    debit: Decimal = ZERO
    credit: Decimal = ZERO

    def __post_init__(self) -> None:
        debit = Decimal(self.debit)
        credit = Decimal(self.credit)
        object.__setattr__(self, "debit", debit.quantize(ZERO))
        object.__setattr__(self, "credit", credit.quantize(ZERO))
        if self.debit < ZERO or self.credit < ZERO:
            raise ValueError("debit and credit must be >= 0")
        if self.debit > ZERO and self.credit > ZERO:
            raise ValueError("a line is debit or credit, not both")
        if self.debit == ZERO and self.credit == ZERO:
            raise EmptyEvent("line has no amount")


def post_event(
    session: Session, event_id: str, lines: Sequence[Line]
) -> Literal["posted", "duplicate"]:
    """Insert a balanced journal for event_id, or no-op if that id already posted.

    There is no API to UPDATE entries. A refund is a new event_id with new lines.
    """
    if not event_id or not event_id.strip():
        raise ValueError("event_id is required")

    debit_total = sum((line.debit for line in lines), ZERO)
    credit_total = sum((line.credit for line in lines), ZERO)
    if not lines:
        raise EmptyEvent("event has no lines")
    if debit_total != credit_total:
        raise UnbalancedEvent(
            f"debits {debit_total} != credits {credit_total} for {event_id}"
        )

    claimed = session.execute(
        text(
            """
            INSERT INTO processed_events (event_id)
            VALUES (:event_id)
            ON CONFLICT (event_id) DO NOTHING
            RETURNING event_id
            """
        ),
        {"event_id": event_id},
    ).first()
    if claimed is None:
        return "duplicate"

    for line in lines:
        session.execute(
            text(
                """
                INSERT INTO entries (event_id, account_id, debit, credit)
                VALUES (:event_id, :account_id, :debit, :credit)
                """
            ),
            {
                "event_id": event_id,
                "account_id": line.account_id,
                "debit": str(line.debit),
                "credit": str(line.credit),
            },
        )
    return "posted"
