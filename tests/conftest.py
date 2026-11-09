import pytest
from sqlalchemy import text

from stripe_ledger.db import apply_schema, get_session


@pytest.fixture(scope="session", autouse=True)
def schema() -> None:
    apply_schema()


@pytest.fixture
def session():
    s = get_session()
    s.execute(text("TRUNCATE entries, processed_events"))
    s.commit()
    try:
        yield s
        s.commit()
    finally:
        s.close()
