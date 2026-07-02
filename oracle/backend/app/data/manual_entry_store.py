"""Persistence for manual entries (Phase 3 §2.1): read/write ManualDatum rows
and convert them to/from the Datum/Provenance contract from contract.py."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.data.contract import Datum, Provenance, Source, Unit, Verification
from app.data.manual_entry import DATASET_FIELDS, VALUATION_FIELDS
from app.db.models import ManualDatum
from app.db.session import get_session


def _row_to_datum(row: ManualDatum) -> Datum:
    unit = DATASET_FIELDS.get(row.field) or VALUATION_FIELDS.get(row.field) or Unit.INR
    source = Source.ESTIMATE if row.source == "estimate" else Source.USER_ENTERED
    return Datum(
        value=row.value,
        unit=unit,
        provenance=Provenance(source, Verification.UNVERIFIABLE, date.fromisoformat(row.as_of)),
        label=row.field,
    )


def load_manual_data(ticker: str) -> dict[str, Datum]:
    """All manual entries for a ticker, keyed by field name."""
    session = get_session()
    try:
        rows = session.query(ManualDatum).filter(ManualDatum.ticker == ticker).all()
        return {row.field: _row_to_datum(row) for row in rows}
    finally:
        session.close()


def save_manual_datum(ticker: str, field: str, value: float, as_of: str, source: str, rationale: str = "") -> None:
    session = get_session()
    try:
        row = (
            session.query(ManualDatum)
            .filter(ManualDatum.ticker == ticker, ManualDatum.field == field)
            .one_or_none()
        )
        if row is None:
            row = ManualDatum(ticker=ticker, field=field, updated_at=datetime.now(timezone.utc))
            session.add(row)
        row.value = value
        row.as_of = as_of
        row.source = source
        row.rationale = rationale
        row.updated_at = datetime.now(timezone.utc)
        session.commit()
    finally:
        session.close()


def delete_manual_datum(ticker: str, field: str) -> None:
    session = get_session()
    try:
        row = (
            session.query(ManualDatum)
            .filter(ManualDatum.ticker == ticker, ManualDatum.field == field)
            .one_or_none()
        )
        if row is not None:
            session.delete(row)
            session.commit()
    finally:
        session.close()
