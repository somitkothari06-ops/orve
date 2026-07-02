"""Manual-entry tests (Phase 3 §2.1): provenance-correct, fills gaps only,
never coerces missing to 0, feeds valuation-only fields correctly."""

from dataclasses import dataclass
from datetime import date

import pandas as pd
import pytest

from app.data.contract import Source, Verification
from app.data.dataset import ingest_from_yfinance
from app.data.manual_entry import (
    ManualEntryInput,
    apply_manual_overrides,
    build_manual_datum,
    known_field,
    valuation_overrides,
)


@dataclass
class FakeStock:
    ticker: str
    info: dict
    price_history: pd.DataFrame
    financials: pd.DataFrame
    balance_sheet: pd.DataFrame
    cashflow: pd.DataFrame
    quarterly_financials: pd.DataFrame = None

    def __post_init__(self):
        if self.quarterly_financials is None:
            self.quarterly_financials = pd.DataFrame()


def _frame(rows: dict, col="2024-03-31") -> pd.DataFrame:
    return pd.DataFrame({pd.Timestamp(col): rows}).rename_axis(index=None)


def _stock_missing_equity():
    prices = pd.DataFrame({"Close": [1000.0]}, index=pd.to_datetime(["2026-06-25"]))
    info = {"currency": "INR", "financialCurrency": "INR", "longName": "Test Co", "sharesOutstanding": 1_000_000}
    financials = _frame({"Total Revenue": 1_000_000_000, "Net Income": 100_000_000, "Diluted Average Shares": 1_000_000})
    balance = _frame({"Total Debt": 0})  # no equity_book_value line at all
    cashflow = _frame({"Free Cash Flow": 80_000_000})
    return FakeStock("TEST.NS", info, prices, financials, balance, cashflow)


def test_known_field_accepts_dataset_and_valuation_fields():
    assert known_field("equity_book_value")
    assert known_field("peer_pe.forward_eps")
    assert not known_field("not_a_real_field")


def test_build_manual_datum_tags_user_entered_by_default():
    d = build_manual_datum(ManualEntryInput("equity_book_value", 5_000_000_000, date(2026, 6, 28)))
    assert d.provenance.source == Source.USER_ENTERED
    assert d.provenance.verification == Verification.UNVERIFIABLE  # never silently verified


def test_valuation_only_fields_are_always_estimates():
    d = build_manual_datum(ManualEntryInput("peer_pe.forward_eps", 42.0, date(2026, 6, 28)))
    assert d.provenance.source == Source.ESTIMATE


def test_unknown_field_raises():
    with pytest.raises(ValueError):
        build_manual_datum(ManualEntryInput("not_a_field", 1.0, date(2026, 6, 28)))


def test_manual_entry_fills_missing_dataset_field():
    ds = ingest_from_yfinance(_stock_missing_equity(), fx_rate=1.0)
    assert ds.equity_book_value.is_missing  # confirm the gap exists first

    entries = {"equity_book_value": build_manual_datum(ManualEntryInput("equity_book_value", 5_000_000_000, date(2026, 6, 28)))}
    filled = apply_manual_overrides(ds, entries)
    assert not filled.equity_book_value.is_missing
    assert filled.equity_book_value.value == 5_000_000_000
    assert filled.equity_book_value.provenance.source == Source.USER_ENTERED


def test_manual_entry_never_overwrites_present_value():
    ds = ingest_from_yfinance(_stock_missing_equity(), fx_rate=1.0)
    assert not ds.revenue.is_missing
    original = ds.revenue.value

    entries = {"revenue": build_manual_datum(ManualEntryInput("revenue", 999.0, date(2026, 6, 28)))}
    unchanged = apply_manual_overrides(ds, entries)
    assert unchanged.revenue.value == original  # manual entry did NOT clobber a real value


def test_valuation_overrides_builds_method_dict():
    entries = {
        "peer_pe.forward_eps": build_manual_datum(ManualEntryInput("peer_pe.forward_eps", 80.0, date(2026, 6, 28))),
        "peer_pe.peer_avg_forward_pe": build_manual_datum(ManualEntryInput("peer_pe.peer_avg_forward_pe", 22.0, date(2026, 6, 28))),
    }
    out = valuation_overrides(entries)
    assert out == {"peer_pe": {"forward_eps": 80.0, "peer_avg_forward_pe": 22.0}}


def test_valuation_overrides_skips_missing():
    out = valuation_overrides({})
    assert out == {}
