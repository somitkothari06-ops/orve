import os
import logging
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Base

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")
if DATABASE_URL:
    engine = create_engine(DATABASE_URL)
else:
    DB_PATH = Path(__file__).resolve().parents[3] / "data" / "oracle.db"
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{DB_PATH}")

SessionLocal = sessionmaker(bind=engine)


def init_db() -> None:
    # Migrate veda_universe_stock from single-ticker PK to user-isolated
    # composite key if the old schema exists.
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()
    if "veda_universe_stock" in existing_tables:
        cols = {c["name"] for c in inspector.get_columns("veda_universe_stock")}
        if "user_id" not in cols:
            logger.info("Migrating veda_universe_stock: adding user_id column + composite PK")
            with engine.begin() as conn:
                conn.execute(text("DROP TABLE IF EXISTS veda_universe_stock"))
                conn.execute(text("DROP TABLE IF EXISTS orve_user"))

    # BUG-030: user-isolate price_alert, decision_log, veda_portfolio_holding.
    # price_alert / decision_log keep their PK — a plain ADD COLUMN preserves
    # existing rows, assigning them to the legacy "default" user.
    for table in ("price_alert", "decision_log"):
        if table in existing_tables:
            cols = {c["name"] for c in inspector.get_columns(table)}
            if "user_id" not in cols:
                logger.info("Migrating %s: adding user_id column (existing rows -> 'default')", table)
                with engine.begin() as conn:
                    conn.execute(text(
                        f"ALTER TABLE {table} ADD COLUMN user_id VARCHAR NOT NULL DEFAULT 'default'"
                    ))

    # veda_portfolio_holding needs a composite (user_id, ticker) PK — SQLite
    # can't alter a PK in place, so rebuild the table, preserving rows under
    # the "default" user.
    if "veda_portfolio_holding" in existing_tables:
        cols = {c["name"] for c in inspector.get_columns("veda_portfolio_holding")}
        if "user_id" not in cols:
            logger.info("Migrating veda_portfolio_holding: rebuild with composite (user_id, ticker) PK")
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE veda_portfolio_holding RENAME TO veda_portfolio_holding_old"))
            Base.metadata.tables["veda_portfolio_holding"].create(engine)
            with engine.begin() as conn:
                conn.execute(text(
                    "INSERT INTO veda_portfolio_holding "
                    "(user_id, ticker, shares, avg_cost_per_share, notes, added_at, updated_at) "
                    "SELECT 'default', ticker, shares, avg_cost_per_share, notes, added_at, updated_at "
                    "FROM veda_portfolio_holding_old"
                ))
                conn.execute(text("DROP TABLE veda_portfolio_holding_old"))

    Base.metadata.create_all(engine)


def get_session() -> Session:
    return SessionLocal()
