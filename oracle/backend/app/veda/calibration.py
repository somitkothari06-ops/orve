"""Calibration + benchmarks (Phase 5 §1.5): quarterly readout comparing
conviction buckets and benchmark indices. Risk-adjusted (Sharpe)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from math import sqrt

from app.data import store

BANK_RATE_PCT = 6.5  # Current Indian bank rate (approximate)
NIFTY_TICKER = "^NSEI"
MIDCAP_TICKER = "^NSEMIDCAP150"


@dataclass
class BenchmarkReturns:
    nifty_50_cagr: float | None
    midcap_150_cagr: float | None
    bank_rate_pct: float = BANK_RATE_PCT
    nifty_sharpe: float | None = None
    midcap_sharpe: float | None = None

    def to_dict(self) -> dict:
        return {
            "nifty_50_cagr": round(self.nifty_50_cagr, 2) if self.nifty_50_cagr is not None else None,
            "midcap_150_cagr": round(self.midcap_150_cagr, 2) if self.midcap_150_cagr is not None else None,
            "bank_rate_pct": self.bank_rate_pct,
            "nifty_sharpe": round(self.nifty_sharpe, 3) if self.nifty_sharpe is not None else None,
            "midcap_sharpe": round(self.midcap_sharpe, 3) if self.midcap_sharpe is not None else None,
        }


@dataclass
class CalibrationReadout:
    as_of: str
    high_conviction_return_pct: float | None
    low_conviction_return_pct: float | None
    excluded_return_pct: float | None
    portfolio_cagr: float | None
    portfolio_sharpe: float | None
    benchmarks: BenchmarkReturns | None
    beats_nifty: bool | None = None
    beats_midcap: bool | None = None
    beats_bank_rate: bool | None = None
    after_tax_return_pct: float | None = None

    def to_dict(self) -> dict:
        return {
            "as_of": self.as_of,
            "high_conviction_return_pct": round(self.high_conviction_return_pct, 2) if self.high_conviction_return_pct is not None else None,
            "low_conviction_return_pct": round(self.low_conviction_return_pct, 2) if self.low_conviction_return_pct is not None else None,
            "excluded_return_pct": round(self.excluded_return_pct, 2) if self.excluded_return_pct is not None else None,
            "portfolio_cagr": round(self.portfolio_cagr, 2) if self.portfolio_cagr is not None else None,
            "portfolio_sharpe": round(self.portfolio_sharpe, 3) if self.portfolio_sharpe is not None else None,
            "benchmarks": self.benchmarks.to_dict() if self.benchmarks else None,
            "beats_nifty": self.beats_nifty,
            "beats_midcap": self.beats_midcap,
            "beats_bank_rate": self.beats_bank_rate,
            "after_tax_return_pct": round(self.after_tax_return_pct, 2) if self.after_tax_return_pct is not None else None,
        }


def _fetch_benchmark_returns(ticker: str, period_years: int = 3) -> tuple[float | None, float | None]:
    """Fetch a benchmark's CAGR and Sharpe ratio over the period."""
    try:
        hist = store.price_history(ticker, f"{period_years}y", use_session=False, auto_adjust=True)
        if hist.empty or len(hist) < 60:
            return None, None
        close = hist["Close"]
        total_return = (close.iloc[-1] / close.iloc[0]) - 1
        cagr = ((1 + total_return) ** (1 / period_years) - 1) if total_return >= -1 else None
        daily_returns = close.pct_change().dropna()
        if len(daily_returns) > 0 and cagr is not None:
            excess_daily = daily_returns - BANK_RATE_PCT / 100 / 252
            sharpe = (excess_daily.mean() / excess_daily.std()) * sqrt(252) if excess_daily.std() > 0 else None
        else:
            sharpe = None
        return cagr, sharpe
    except Exception:
        return None, None


def compute_calibration(
    portfolio_holdings: list[dict],
    ranking_snapshots: list[dict],
    period_years: int = 3,
    stcg_tax_rate: float = 0.15,
    as_of: str | None = None,
) -> CalibrationReadout:
    """Compute a calibration readout comparing conviction buckets and benchmarks."""
    if as_of is None:
        as_of = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    total_return = 0.0
    high_conv_returns = []
    low_conv_returns = []
    excluded_returns = []

    for snap in ranking_snapshots:
        upside = snap.get("upside_pct")
        if upside is None:
            continue
        mos_flag = snap.get("mos_flag", False)
        if mos_flag:
            high_conv_returns.append(upside)
        else:
            low_conv_returns.append(upside)

    high_conv_return_pct = (sum(high_conv_returns) / len(high_conv_returns)) if high_conv_returns else None
    low_conv_return_pct = (sum(low_conv_returns) / len(low_conv_returns)) if low_conv_returns else None

    portfolio_value = sum(h.get("current_value", 0) or 0 for h in portfolio_holdings)
    total_cost = sum(h.get("cost_basis", 0) or 0 for h in portfolio_holdings)
    portfolio_cagr = ((portfolio_value / total_cost) ** (1 / max(period_years, 1)) - 1) if total_cost > 0 else None
    after_tax = portfolio_cagr * (1 - stcg_tax_rate) if portfolio_cagr is not None else None

    nifty_cagr, nifty_sharpe = _fetch_benchmark_returns(NIFTY_TICKER, period_years)
    midcap_cagr, midcap_sharpe = _fetch_benchmark_returns(MIDCAP_TICKER, period_years)

    benchmarks = BenchmarkReturns(
        nifty_50_cagr=nifty_cagr,
        midcap_150_cagr=midcap_cagr,
        nifty_sharpe=nifty_sharpe,
        midcap_sharpe=midcap_sharpe,
    )

    beats_nifty = (portfolio_cagr or 0) > (nifty_cagr or 0) if portfolio_cagr is not None and nifty_cagr is not None else None
    beats_midcap = (portfolio_cagr or 0) > (midcap_cagr or 0) if portfolio_cagr is not None and midcap_cagr is not None else None
    beats_bank_rate = (portfolio_cagr or 0) > (BANK_RATE_PCT / 100) if portfolio_cagr is not None else None

    return CalibrationReadout(
        as_of=as_of,
        high_conviction_return_pct=high_conv_return_pct,
        low_conviction_return_pct=low_conv_return_pct,
        excluded_return_pct=safe_mean(excluded_returns) if excluded_returns else None,
        portfolio_cagr=portfolio_cagr,
        portfolio_sharpe=None,
        benchmarks=benchmarks,
        beats_nifty=beats_nifty,
        beats_midcap=beats_midcap,
        beats_bank_rate=beats_bank_rate,
        after_tax_return_pct=after_tax,
    )


def safe_mean(values: list) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)
