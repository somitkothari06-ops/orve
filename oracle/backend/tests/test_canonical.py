"""Data-layer contract tests (§4). Pure, deterministic, no network."""

import math
from datetime import date

import pytest

from app.data.canonical import (
    FXRate,
    compute_net_debt,
    confidence_score,
    convert_currency,
    crore_to_rupees,
    fiscal_quarter_label,
    fiscal_year_label,
    reconcile,
    rupees_to_crore,
)
from app.data.contract import (
    MissingInput,
    Source,
    Unit,
    Verification,
    computed_datum,
    filing_datum,
    missing,
)


# --- §4.1 units --------------------------------------------------------------
def test_crore_round_trips_to_rupees():
    assert crore_to_rupees(1) == 10_000_000
    assert crore_to_rupees(42_226) == 42_226 * 10_000_000
    assert math.isclose(rupees_to_crore(crore_to_rupees(123.45)), 123.45)


# --- §4.2 FX ----------------------------------------------------------------
def test_fx_conversion_applies_rate():
    fx = FXRate("USD", "INR", 83.0, date(2026, 6, 28))
    assert convert_currency(100, fx) == 8300.0


def test_fx_rejects_nonpositive_rate():
    with pytest.raises(ValueError):
        convert_currency(100, FXRate("USD", "INR", 0.0, date(2026, 6, 28)))


# --- §4.3 fiscal year -------------------------------------------------------
def test_fiscal_year_march_belongs_to_that_year():
    # Mar-2024 close => FY24 (Apr-2023 -> Mar-2024)
    assert fiscal_year_label(date(2024, 3, 31)) == "FY24"


def test_fiscal_year_december_rolls_to_next():
    # Dec-2023 close => part of FY24
    assert fiscal_year_label(date(2023, 12, 31)) == "FY24"
    # Apr-2023 => FY24
    assert fiscal_year_label(date(2023, 4, 1)) == "FY24"


def test_fiscal_quarter_labels():
    assert fiscal_quarter_label(date(2023, 6, 30)) == "Q1FY24"   # Apr-Jun
    assert fiscal_quarter_label(date(2023, 9, 30)) == "Q2FY24"   # Jul-Sep
    assert fiscal_quarter_label(date(2023, 12, 31)) == "Q3FY24"  # Oct-Dec
    assert fiscal_quarter_label(date(2024, 3, 31)) == "Q4FY24"   # Jan-Mar


# --- §4.5 net debt ----------------------------------------------------------
def test_net_debt_formula_with_and_without_leases():
    nd = compute_net_debt(
        borrowings_ex_leases=1000.0,
        lease_liabilities=200.0,
        cash_and_equivalents=300.0,
        current_investments=100.0,
    )
    # base = 1000 - 300 - 100 = 600
    assert nd.without_leases == 600.0
    assert nd.with_leases == 800.0  # +200 leases


def test_net_debt_operational_vs_cwip_split():
    nd = compute_net_debt(
        borrowings_ex_leases=1000.0,
        lease_liabilities=0.0,
        cash_and_equivalents=100.0,
        current_investments=0.0,
        cwip_borrowings=400.0,
    )
    assert nd.cwif == 400.0
    # operational = (1000 - 400) - 100 = 500
    assert nd.operational == 500.0


def test_net_debt_can_be_negative_net_cash():
    nd = compute_net_debt(100.0, 0.0, 500.0, 200.0)
    assert nd.without_leases == -600.0  # net cash


# --- §4.8 reconciliation + confidence ---------------------------------------
def test_reconcile_passes_within_tolerance():
    check = reconcile("ttm vs 4Q", 1000.0, 1015.0, tolerance_pct=2.0)
    assert check.passed


def test_reconcile_flags_break():
    check = reconcile("segments vs consolidated", 1000.0, 1200.0, tolerance_pct=2.0)
    assert not check.passed
    assert "off by" in check.note


def test_confidence_drops_with_breaks_and_missing():
    good = reconcile("a", 100, 100)
    bad = reconcile("b", 100, 150)
    assert confidence_score([good], 0) == 100.0
    assert confidence_score([bad], 0) == 80.0
    assert confidence_score([bad], 2) == 50.0  # 100 - 20 - 30


# --- §4.9 missing data is never 0 -------------------------------------------
def test_missing_datum_is_not_zero():
    d = missing("revenue", "not reported", Unit.INR, date(2026, 6, 28))
    assert d.is_missing
    assert d.value is None  # NOT 0


def test_require_raises_on_missing():
    d = missing("fcf", "loss-making, no positive FCF", Unit.INR, date(2026, 6, 28))
    with pytest.raises(MissingInput):
        d.require()


def test_present_datum_require_returns_value():
    d = computed_datum(1234.0, "equity_value", Unit.INR, date(2026, 6, 28))
    assert d.require() == 1234.0


# --- §4.7 provenance defaults ------------------------------------------------
def test_filing_datum_is_company_claim_until_checked():
    d = filing_datum(500.0, "revenue", Unit.INR, date(2026, 6, 28))
    assert d.provenance.source == Source.REGULATORY_FILING
    assert d.provenance.verification == Verification.COMPANY_CLAIM_ONLY


def test_computed_datum_is_independently_verifiable():
    d = computed_datum(10.0, "eps", Unit.PER_SHARE, date(2026, 6, 28))
    assert d.provenance.verification == Verification.INDEPENDENTLY_VERIFIABLE
