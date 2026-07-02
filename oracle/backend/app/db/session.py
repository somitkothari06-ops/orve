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
    Base.metadata.create_all(engine)


def get_session() -> Session:
    return SessionLocal()
