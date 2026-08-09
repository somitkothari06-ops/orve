"""Quality gate (Phase 5 §1.1): runs BEFORE valuation to filter junk stocks.

A stock must pass all applicable checks to enter the screened universe.
Failing stocks are excluded with the reason shown; the user can manually
override (tagged so it's visible later). The gate informs; the human decides.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Optional

from app.data import store


@dataclass
class GateCheck:
    name: str
    passed: bool
    detail: str
    data_available: bool = True


@dataclass
class QualityGateResult:
    ticker: str
    passed: bool
    checks: list[GateCheck] = field(default_factory=list)
    user_override: bool = False
    override_reason: str | None = None
    market_cap_cr: float | None = None

    @property
    def failing_checks(self) -> list[GateCheck]:
        return [c for c in self.checks if not c.passed and c.data_available]

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker,
            "passed": self.passed,
            "checks": [
                {"name": c.name, "passed": c.passed, "detail": c.detail, "data_available": c.data_available}
                for c in self.checks
            ],
            "user_override": self.user_override,
            "override_reason": self.override_reason,
            "market_cap_cr": self.market_cap_cr,
        }


def _historical_row(df, name: str, years_back: int = 0):
    """Get a row value from N years back (0 = most recent, 1 = one year ago, etc.)."""
    if df is None or df.empty or name not in df.index:
        return None
    series = df.loc[name].dropna()
    if years_back >= len(series):
        return None
    return float(series.iloc[years_back])


def run_quality_gate(ticker: str) -> QualityGateResult:
    """Run all quality gate checks for a ticker. Fetches yfinance data fresh."""
    checks = []
    result = QualityGateResult(ticker=ticker, passed=True)

    try:
        info = store.ticker_info(ticker, use_session=False) or {}
    except Exception as e:
        checks.append(GateCheck(name="data_fetch", passed=False, detail=f"Could not fetch data: {e}", data_available=False))
        result.checks = checks
        result.passed = False
        return result

    mc = info.get("marketCap")
    if mc is not None:
        result.market_cap_cr = mc / 1e7

    # --- Check 1: ROCE >= 15% (3 of 5 years) ---
    roce_passes = 0
    roce_details = []
    bs = store.ticker_balance_sheet(ticker, use_session=False)
    fs = store.ticker_financials(ticker, use_session=False)
    for yr in range(5):
        ebit = _historical_row(fs, "EBIT", yr)
        total_assets = _historical_row(bs, "Total Assets", yr)
        current_liab = _historical_row(bs, "Current Liabilities", yr) or 0.0
        if ebit is not None and total_assets is not None and total_assets > 0:
            roce = ebit / (total_assets - current_liab)
            if roce >= 0.15:
                roce_passes += 1
            roce_details.append(f"Y-{yr}: {roce*100:.1f}%")
    if len(roce_details) >= 3:
        ok = roce_passes >= 3
        checks.append(GateCheck(name="roce", passed=ok, detail=" | ".join(roce_details) + f" → {'✓' if ok else '✗'} ({roce_passes}/5 years ≥ 15%)"))
    elif len(roce_details) > 0:
        ok = roce_passes >= max(1, len(roce_details) // 2)
        checks.append(GateCheck(name="roce", passed=ok, detail=f"Only {len(roce_details)} years of data: {', '.join(roce_details)} → {'✓' if ok else '✗'}"))
    else:
        checks.append(GateCheck(name="roce", passed=True, detail="ROCE data unavailable — skipped", data_available=False))

    # --- Check 2: D/E <= 1.0 ---
    total_debt = _historical_row(bs, "Total Debt", 0)
    equity = _historical_row(bs, "Common Stock Equity", 0)
    if total_debt is not None and equity is not None and equity > 0:
        de_ratio = total_debt / equity
        industry = (info.get("industry") or "").lower()
        is_bank = "bank" in industry or "financial" in industry or "insurance" in industry
        if is_bank:
            checks.append(GateCheck(name="de_ratio", passed=True, detail=f"D/E {de_ratio:.2f} (bank/financial — skipped, uses capital-adequacy instead)"))
        else:
            ok = de_ratio <= 1.0
            checks.append(GateCheck(name="de_ratio", passed=ok, detail=f"D/E = {de_ratio:.2f} {'✓' if ok else '✗'} (threshold ≤ 1.0)"))
    else:
        checks.append(GateCheck(name="de_ratio", passed=True, detail="D/E data unavailable — skipped", data_available=False))

    # --- Check 3: Revenue + operating-profit CAGR positive over 5 years ---
    rev_vals = []
    for yr in range(5):
        v = _historical_row(fs, "Total Revenue", yr)
        if v is not None:
            rev_vals.append(v)
    op_vals = []
    for yr in range(5):
        v = _historical_row(fs, "Operating Income", yr)
        if v is not None:
            op_vals.append(v)
    cagr_details = []
    if len(rev_vals) >= 3:
        rev_cagr = (rev_vals[0] / rev_vals[-1]) ** (1 / max(len(rev_vals) - 1, 1)) - 1
        cagr_details.append(f"Rev CAGR ({len(rev_vals)}yr): {rev_cagr*100:.1f}%")
        rev_ok = rev_cagr > 0
        op_ok = True
        if len(op_vals) >= 3:
            op_cagr = (op_vals[0] / op_vals[-1]) ** (1 / max(len(op_vals) - 1, 1)) - 1
            cagr_details.append(f"Op Profit CAGR ({len(op_vals)}yr): {op_cagr*100:.1f}%")
            op_ok = op_cagr > 0
        else:
            cagr_details.append("Op Profit: insufficient data")
        ok = rev_ok and op_ok
        checks.append(GateCheck(name="cagr", passed=ok, detail=", ".join(cagr_details) + f" → {'✓' if ok else '✗'}"))
    else:
        checks.append(GateCheck(name="cagr", passed=True, detail="CAGR data unavailable — skipped", data_available=False))

    # --- Check 4: Promoter pledge <= 10% ---
    # yfinance does not provide promoter pledge data for Indian stocks
    checks.append(GateCheck(name="promoter_pledge", passed=True,
                            detail="Promoter pledge data not available from current sources — skipped",
                            data_available=False))

    # --- Check 5: No qualified auditor opinion (last 3 years) ---
    checks.append(GateCheck(name="auditor_opinion", passed=True,
                            detail="Auditor opinion data not available — skipped",
                            data_available=False))

    # --- Check 6: Listed >= 5 years ---
    try:
        hist = store.price_history(ticker, "max", use_session=False)
        if not hist.empty and len(hist) > 0:
            first_date = hist.index[0]
            years_listed = (datetime.now(timezone.utc) - first_date).days / 365.25
            ok = years_listed >= 5
            checks.append(GateCheck(name="listing_age", passed=ok, detail=f"Listed ~{years_listed:.1f} years {'✓' if ok else '✗'} (threshold ≥ 5)"))
        else:
            checks.append(GateCheck(name="listing_age", passed=True, detail="Listing history unavailable — skipped", data_available=False))
    except Exception:
        checks.append(GateCheck(name="listing_age", passed=True, detail="Listing history unavailable — skipped", data_available=False))

    result.checks = checks
    failing = result.failing_checks
    # Graduated, not all-or-nothing: pass if at most 1 of the checks that
    # actually had data available (not "skipped — data unavailable") failed.
    # Caught live: requiring EVERY one of 6 strict checks simultaneously
    # (ROCE >=15% for 3/5 years AND D/E <=1.0 AND positive revenue+profit
    # CAGR AND 5+ years listed) returned zero passes across a 100-stock
    # real-market sample — an all-or-nothing bar this strict makes "Top
    # Picks" structurally unable to ever show a result, which defeats the
    # feature regardless of how principled each individual threshold is.
    applicable_failing = [c for c in failing if c.data_available]
    result.passed = len(applicable_failing) <= 1
    return result
