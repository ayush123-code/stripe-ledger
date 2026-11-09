from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from stripe_ledger.config import settings

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations" / "001_init.sql"

engine: Engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def apply_schema(bind: Engine | None = None) -> None:
    target = bind or engine
    sql = MIGRATIONS.read_text(encoding="utf-8")
    with target.begin() as conn:
        conn.execute(text(sql))


def get_session() -> Session:
    return SessionLocal()
