"""Canonical conversions and the fixed financial formulas (ORVE roadmap §4).

Pure, deterministic, network-free functions — every one is unit-tested. These
are the rules that stop silent, catastrophic bugs: mixing crore with rupees,
mislabelling a December quarter as Q4, coercing missing data to zero, or
netting cash against the wrong borrowings line.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

# --- §4.1 Units --------------------------------------------------------------
# Canonical money unit is INR absolute rupees. These multipliers convert the
# Indian/Western scales that appear in source data; they are used ONLY at the
# ingestion boundary (and the inverse only in the display formatter).
LAKH = 100_000
CRORE = 10_000_000          # 1 crore = 100 lakh = 10^7
MILLION = 1_000_000
BILLION = 1_000_000_000


def crore_to_rupees(x: float) -> float:
    return x * CRORE


def lakh_to_rupees(x: float) -> float:
    return x * LAKH


def million_to_rupees(x: float) -> float:
    return x * MILLION


def billion_to_rupees(x: float) -> float:
    return x * BILLION


def rupees_to_crore(x: float) -> float:
    return x / CRORE


# --- §4.2 Currency / FX ------------------------------------------------------
@dataclass(frozen=True)
class FXRate:
    """An explicit rate with its own as_of date. `rate` is units of `to_ccy`
    per one unit of `from_ccy` (e.g. USDINR rate ~83 means 1 USD = 83 INR)."""

    from_ccy: str
    to_ccy: str
    rate: float
    as_of: date


def convert_currency(value: float, fx: FXRate) -> float:
    """Convert `value` (in fx.from_ccy) into fx.to_ccy. Never call this with a
    value already in the target currency — currencies are never mixed in a
    single calculation (§4.2)."""
    if fx.rate <= 0:
        raise ValueError(f"FX rate must be positive, got {fx.rate}")
    return value * fx.rate


# --- §4.3 Fiscal year (India: FY ends 31 March) ------------------------------
def fiscal_year_label(period_end: date) -> str:
    """Map a statement period-end to its Indian FY label, by the year the FY
    ENDS in. FY24 = Apr-2023 → Mar-2024. A period ending Jan–Mar belongs to the
    FY of that same calendar year; Apr–Dec belongs to the next calendar year's
    FY. Provider calendar-year labels are never trusted (§4.3)."""
    end_year = period_end.year if period_end.month <= 3 else period_end.year + 1
    return f"FY{end_year % 100:02d}"


def fiscal_quarter_label(period_end: date) -> str:
    """Indian fiscal quarter: Q1 Apr–Jun, Q2 Jul–Sep, Q3 Oct–Dec, Q4 Jan–Mar."""
    m = period_end.month
    quarter = {1: "Q4", 2: "Q4", 3: "Q4", 4: "Q1", 5: "Q1", 6: "Q1", 7: "Q2", 8: "Q2", 9: "Q2", 10: "Q3", 11: "Q3", 12: "Q3"}[m]
    return f"{quarter}{fiscal_year_label(period_end)}"


# --- §4.5 Net debt (fixed formula) -------------------------------------------
@dataclass(frozen=True)
class NetDebt:
    """Net debt shown both with and without lease liabilities (§4.5), plus the
    operational-vs-CWIP split for capital-intensive names (CWIP debt distorts
    net-debt/EBITDA). All values in INR absolute rupees."""

    without_leases: float
    with_leases: float
    operational: float | None = None  # borrowings funding operating assets
    cwif: float | None = None         # borrowings funding capital-work-in-progress


def compute_net_debt(
    borrowings_ex_leases: float,
    lease_liabilities: float,
    cash_and_equivalents: float,
    current_investments: float,
    *,
    cwip_borrowings: float | None = None,
) -> NetDebt:
    """net_debt = total_borrowings (incl. lease liabilities) − cash & equivalents
    − current investments (§4.5). Returned with and without leases. If a CWIP
    borrowings figure is supplied, also split operational vs CWIP."""
    base = borrowings_ex_leases - cash_and_equivalents - current_investments
    nd = NetDebt(without_leases=base, with_leases=base + lease_liabilities)
    if cwip_borrowings is not None:
        operational = (borrowings_ex_leases - cwip_borrowings) - cash_and_equivalents - current_investments
        nd = NetDebt(
            without_leases=base,
            with_leases=base + lease_liabilities,
            operational=operational,
            cwif=cwip_borrowings,
        )
    return nd


# --- §4.6 Share count --------------------------------------------------------
@dataclass(frozen=True)
class ShareCount:
    """Per-share math uses diluted weighted shares incl. ESOPs; basic shown
    too. Both are absolute counts, split/bonus-adjusted (§4.6)."""

    diluted_weighted: float | None
    basic: float | None

    def for_per_share(self) -> float:
        if self.diluted_weighted is not None and self.diluted_weighted > 0:
            return self.diluted_weighted
        if self.basic is not None and self.basic > 0:
            return self.basic
        raise ValueError("no usable share count for per-share math")


# --- §4.8 Reconciliation -----------------------------------------------------
@dataclass(frozen=True)
class ReconciliationCheck:
    name: str
    lhs: float
    rhs: float
    tolerance_pct: float
    passed: bool
    note: str

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "lhs": self.lhs,
            "rhs": self.rhs,
            "tolerance_pct": self.tolerance_pct,
            "passed": self.passed,
            "note": self.note,
        }


def reconcile(name: str, lhs: float, rhs: float, tolerance_pct: float = 2.0) -> ReconciliationCheck:
    """Check that two figures tie within tolerance (e.g. TTM vs sum of four
    quarters; segment sums vs consolidated). A break does not raise — it is
    surfaced and lowers the confidence score (§4.8)."""
    scale = max(abs(lhs), abs(rhs), 1e-9)
    diff_pct = abs(lhs - rhs) / scale * 100
    passed = diff_pct <= tolerance_pct
    note = "ties within tolerance" if passed else f"off by {diff_pct:.1f}% (tolerance {tolerance_pct:.1f}%)"
    return ReconciliationCheck(name, lhs, rhs, tolerance_pct, passed, note)


# --- Confidence score --------------------------------------------------------
def confidence_score(reconciliations: list[ReconciliationCheck], missing_required: int) -> float:
    """0–100. Starts at 100; each failed reconciliation and each missing
    required input subtracts. Surfaced in the dossier, never hidden (§4.8)."""
    score = 100.0
    for check in reconciliations:
        if not check.passed:
            score -= 20.0
    score -= 15.0 * missing_required
    return max(0.0, min(100.0, score))
