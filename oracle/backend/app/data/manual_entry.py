"""Manual entry: user-supplied figures that fill gaps yfinance can't give
cleanly (ORVE roadmap Phase 3 §2.1) — segment splits, forward EPS, peer-average
forward P/E, or a missing balance-sheet line.

Every entry is a Datum from the SAME provenance contract Phase 2 created
(app/data/contract.py) — this is not a parallel data model. Entries are tagged
`user_entered` (a stated fact the user is supplying) or `estimate` (the user is
forecasting), each with its own `as_of` date, and they never silently become
`independently_verifiable`.

Two kinds of field are supported:
  - "dataset" fields: top-level CompanyDataset attributes (e.g. "revenue",
    "current_investments") — only applied when the auto-ingested value is
    missing, so manual entry fills gaps rather than overriding good data.
  - "valuation" fields: per-method inputs with no dataset home (e.g.
    "peer_pe.forward_eps", "peer_pe.peer_avg_forward_pe") — always applied,
    since these have no other source.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.data.contract import Datum, Unit, user_datum
from app.data.dataset import CompanyDataset

# Dataset (CompanyDataset) attributes a user may fill in when missing.
DATASET_FIELDS: dict[str, Unit] = {
    "revenue": Unit.INR,
    "ebitda": Unit.INR,
    "ebit": Unit.INR,
    "pat": Unit.INR,
    "fcf": Unit.INR,
    "depreciation_amortisation": Unit.INR,
    "capex": Unit.INR,
    "borrowings_ex_leases": Unit.INR,
    "lease_liabilities": Unit.INR,
    "cash": Unit.INR,
    "current_investments": Unit.INR,
    "equity_book_value": Unit.INR,
    "trailing_eps": Unit.PER_SHARE,
    "book_value_per_share": Unit.PER_SHARE,
    "dividend_per_share": Unit.PER_SHARE,
    "return_on_equity": Unit.RATIO,
}

# Valuation-only inputs with no dataset home; always tagged estimate (the user
# is forecasting a forward figure or a peer aggregate, not reporting a fact).
VALUATION_FIELDS: dict[str, Unit] = {
    "peer_pe.forward_eps": Unit.PER_SHARE,
    "peer_pe.peer_avg_forward_pe": Unit.MULTIPLE,
    "ev_ebitda.run_rate_ebitda": Unit.INR,
}


@dataclass(frozen=True)
class ManualEntryInput:
    field: str
    value: float
    as_of: date
    estimate: bool = False
    rationale: str = ""


def known_field(field: str) -> bool:
    return field in DATASET_FIELDS or field in VALUATION_FIELDS


def build_manual_datum(entry: ManualEntryInput) -> Datum:
    unit = DATASET_FIELDS.get(entry.field) or VALUATION_FIELDS.get(entry.field)
    if unit is None:
        raise ValueError(f"unknown manual-entry field: {entry.field!r}")
    is_estimate = entry.estimate or entry.field in VALUATION_FIELDS
    return user_datum(entry.value, entry.field, unit, entry.as_of, estimate=is_estimate)


def apply_manual_overrides(ds: CompanyDataset, entries: dict[str, Datum]) -> CompanyDataset:
    """Fill missing CompanyDataset fields from manual entries. Only applies
    when the auto-ingested value is missing — manual entry fills gaps, it
    never silently overwrites a good auto-ingested figure (§2.1, §4.9)."""
    overrides = {}
    for field in DATASET_FIELDS:
        datum = getattr(ds, field, None)
        if datum is not None and datum.is_missing and field in entries:
            overrides[field] = entries[field]
    if not overrides:
        return ds
    return _replace_dataset(ds, overrides)


def _replace_dataset(ds: CompanyDataset, overrides: dict[str, Datum]) -> CompanyDataset:
    import dataclasses

    return dataclasses.replace(ds, **overrides)


def valuation_overrides(entries: dict[str, Datum]) -> dict:
    """Build the {method: {field: value}} override block the orchestrator
    expects, from manual valuation-field entries. Only non-missing entries
    are included; the orchestrator's own defaults (None -> N/A) handle the
    rest honestly."""
    out: dict[str, dict] = {}
    for field, unit in VALUATION_FIELDS.items():
        datum = entries.get(field)
        if datum is None or datum.is_missing:
            continue
        method, _, key = field.partition(".")
        out.setdefault(method, {})[key] = datum.value
    return out
