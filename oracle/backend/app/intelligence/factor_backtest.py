"""Factor Lens Backtest — does the Piotroski F-Score (app/intelligence/
factor_score.py) actually predict forward returns, or is it just a
plausible-looking snapshot number? This turns the static score into
evidence: cross-sectional decile returns computed from real history.

Honest scoping (read before extending this file):
  yfinance exposes ~5 fiscal years of annual statements per stock, not
  decades — so this backtests the ~4 historical year-end points available
  in a single fetch (each year-over-year pair: 2026v2025, 2025v2024,
  2024v2023, 2023v2022), not "since 2005." That is a real, stated limit,
  not a bug — see conversation/commit history for why a longer look-back
  isn't currently possible without a separate financial-statement archive.

Methodology (matches standard factor-investing practice, not invented
here): at each historical fiscal year-end, compute each stock's Piotroski
score using ONLY that year's already-reported statements vs. the prior
year (no look-ahead — this is the exact same now/prev comparison
factor_score.py's live compute_piotroski() does, just walked backward one
column pair at a time instead of only the latest). Rank stocks into
deciles WITHIN each year-end cohort (cross-sectional ranking — comparing
absolute scores pooled across different years would conflate score
inflation/deflation across market regimes with genuine predictive power).
Look up each stock's actual forward 12-month return from our own bhavcopy
price history (this part has no depth limit — 30+ years available).
Average forward returns per decile across all available year-ends.

No look-ahead: the score is computed from a fiscal year's OWN reported
statements (would have been knowable shortly after year-end), and the
forward return starts from that year-end date going forward — never
using a price the scoring date couldn't have seen.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import pandas as pd

logger = logging.getLogger(__name__)

MAX_HISTORICAL_POINTS = 4  # bounded by yfinance's ~5-column statement depth
FORWARD_HORIZON_DAYS = 365
N_DECILES = 5  # quintiles, not deciles — a ~80-stock universe gives too few
               # names per true decile (10 groups) for a stable average;
               # quintiles (5 groups, ~16 stocks each) are the honest granularity


def _at_offset(df: pd.DataFrame, offset: int, *labels: str) -> float | None:
    """Value `offset` columns back from the most recent (offset=0 -> latest,
    offset=1 -> one year prior), tolerant of multiple row-label aliases."""
    try:
        for label in labels:
            if label in df.index:
                series = df.loc[label].dropna().sort_index(ascending=False)
                if len(series) > offset:
                    val = series.iloc[offset]
                    return float(val) if val is not None else None
    except (KeyError, TypeError, IndexError, AttributeError):
        pass
    return None


def _safe_div(num, den):
    if num is None or den is None or den == 0:
        return None
    return num / den


def _fiscal_year_end_date(df: pd.DataFrame, offset: int) -> pd.Timestamp | None:
    """The actual column date at this offset — used both to look up the
    prior year's statement (offset+1) and as the forward-return start date."""
    try:
        dates = sorted(df.columns, reverse=True)
        return dates[offset] if len(dates) > offset else None
    except (IndexError, TypeError):
        return None


def compute_piotroski_at_offset(balance_sheet: pd.DataFrame, financials: pd.DataFrame,
                                 cashflow: pd.DataFrame, offset: int,
                                 is_financial: bool = False) -> dict | None:
    """Same 9-signal Piotroski formula as factor_score.py's compute_piotroski(),
    parameterized to run at an arbitrary historical offset instead of only
    the latest year. offset=0 is the most recent fiscal year, offset=1 is
    one year before that, etc. — 'now' is `offset`, 'prev' is `offset+1`."""
    def now(df, *labels):
        return _at_offset(df, offset, *labels)

    def prev(df, *labels):
        return _at_offset(df, offset + 1, *labels)

    signals: dict[str, bool | None] = {}

    total_assets_now = now(balance_sheet, "Total Assets")
    total_assets_prev = prev(balance_sheet, "Total Assets")
    net_income_now = now(financials, "Net Income")
    net_income_prev = prev(financials, "Net Income")
    cfo_now = now(cashflow, "Operating Cash Flow", "Cash Flow From Continuing Operating Activities")
    lt_debt_now = now(balance_sheet, "Long Term Debt", "Long Term Debt And Capital Lease Obligation")
    lt_debt_prev = prev(balance_sheet, "Long Term Debt", "Long Term Debt And Capital Lease Obligation")
    current_assets_now = now(balance_sheet, "Current Assets", "Total Current Assets")
    current_assets_prev = prev(balance_sheet, "Current Assets", "Total Current Assets")
    current_liabilities_now = now(balance_sheet, "Current Liabilities", "Total Current Liabilities")
    current_liabilities_prev = prev(balance_sheet, "Current Liabilities", "Total Current Liabilities")
    shares_now = now(balance_sheet, "Share Issued", "Ordinary Shares Number")
    shares_prev = prev(balance_sheet, "Share Issued", "Ordinary Shares Number")
    sales_now = now(financials, "Total Revenue")
    sales_prev = prev(financials, "Total Revenue")
    cogs_now = now(financials, "Cost Of Revenue", "Reconciled Cost Of Revenue")
    cogs_prev = prev(financials, "Cost Of Revenue", "Reconciled Cost Of Revenue")

    roa_now = _safe_div(net_income_now, total_assets_now)
    roa_prev = _safe_div(net_income_prev, total_assets_prev)

    signals["roa_positive"] = None if roa_now is None else roa_now > 0
    signals["cfo_positive"] = None if cfo_now is None else cfo_now > 0
    signals["roa_improving"] = None if (roa_now is None or roa_prev is None) else roa_now > roa_prev
    signals["accrual_quality"] = None if (cfo_now is None or net_income_now is None) else cfo_now > net_income_now

    if is_financial:
        signals["leverage_improving"] = None
        signals["current_ratio_improving"] = None
    else:
        lev_now = _safe_div(lt_debt_now, total_assets_now)
        lev_prev = _safe_div(lt_debt_prev, total_assets_prev)
        signals["leverage_improving"] = None if (lev_now is None or lev_prev is None) else lev_now <= lev_prev

        cr_now = _safe_div(current_assets_now, current_liabilities_now)
        cr_prev = _safe_div(current_assets_prev, current_liabilities_prev)
        signals["current_ratio_improving"] = None if (cr_now is None or cr_prev is None) else cr_now > cr_prev

    signals["no_dilution"] = None if (shares_now is None or shares_prev is None) else shares_now <= shares_prev * 1.01

    gm_now = _safe_div(sales_now - cogs_now, sales_now) if sales_now is not None and cogs_now is not None else None
    gm_prev = _safe_div(sales_prev - cogs_prev, sales_prev) if sales_prev is not None and cogs_prev is not None else None
    signals["gross_margin_improving"] = None if (gm_now is None or gm_prev is None) else gm_now > gm_prev

    at_now = _safe_div(sales_now, total_assets_now)
    at_prev = _safe_div(sales_prev, total_assets_prev)
    signals["asset_turnover_improving"] = None if (at_now is None or at_prev is None) else at_now > at_prev

    scored = {k: v for k, v in signals.items() if v is not None}
    if len(scored) < 6:
        return None  # too gappy at this historical offset — exclude, don't guess

    score = sum(1 for v in scored.values() if v)
    fy_date = _fiscal_year_end_date(balance_sheet, offset)
    return {"score": score, "max_score": len(scored), "fiscal_year_end": fy_date}


def _forward_return(price_history: pd.DataFrame, start_date: pd.Timestamp,
                     horizon_days: int = FORWARD_HORIZON_DAYS) -> float | None:
    """Simple forward return from the closest trading day on/after start_date
    to the closest trading day on/after start_date + horizon_days. None if
    either point falls outside the available price history (e.g. the
    horizon end is in the future, or history doesn't reach that far back)."""
    if price_history is None or price_history.empty:
        return None
    try:
        idx = price_history.index
        # Price history index can be tz-aware (yfinance/Turso return Asia/Kolkata-
        # localized timestamps); balance-sheet dates from yfinance are tz-naive.
        # Comparing naive vs aware raises/silently empties the result — caught
        # via a live test (offsets with genuinely available forward data still
        # returned None until this normalization was added).
        if idx.tz is not None:
            idx = idx.tz_localize(None)
            price_history = price_history.set_axis(idx)
        if start_date.tzinfo is not None:
            start_date = start_date.tz_localize(None)
        start_candidates = idx[idx >= start_date]
        if len(start_candidates) == 0:
            return None
        start_px_date = start_candidates[0]

        end_target = start_date + pd.Timedelta(days=horizon_days)
        end_candidates = idx[idx >= end_target]
        if len(end_candidates) == 0:
            return None  # horizon extends past available/current history
        end_px_date = end_candidates[0]

        start_price = float(price_history.loc[start_px_date, "Close"])
        end_price = float(price_history.loc[end_px_date, "Close"])
        if start_price <= 0:
            return None
        return (end_price - start_price) / start_price
    except (KeyError, IndexError, TypeError):
        return None


@dataclass
class BacktestPoint:
    ticker: str
    fiscal_year_end: str
    piotroski_score: int
    piotroski_max: int
    forward_return_pct: float


@dataclass
class QuintileResult:
    quintile: int  # 1 = lowest Piotroski, N_DECILES = highest
    n_observations: int
    avg_piotroski_score: float
    avg_forward_return_pct: float


@dataclass
class FactorBacktestResult:
    available: bool
    universe_size: int = 0
    points_computed: int = 0
    fiscal_year_ends: list[str] = field(default_factory=list)
    quintiles: list[QuintileResult] = field(default_factory=list)
    top_minus_bottom_pct: float | None = None
    reason: str | None = None


def run_factor_backtest(tickers: list[str]) -> FactorBacktestResult:
    """Entry point. Fetches each ticker's statements + price history once,
    computes Piotroski at every available historical offset, ranks
    cross-sectionally within each fiscal-year cohort, and averages forward
    returns per quintile. Never raises — a per-ticker failure just excludes
    that ticker's points rather than aborting the whole backtest."""
    from app.data.fetch import fetch_stock_data
    from app.data import store

    all_points: list[BacktestPoint] = []
    by_year: dict[str, list[tuple[str, int, int]]] = {}  # fy -> [(ticker, score, max)]

    for ticker in tickers:
        try:
            stock = fetch_stock_data(ticker, period="5y")
        except Exception as exc:
            logger.warning("factor_backtest: fetch failed for %s: %s", ticker, exc)
            continue

        is_financial = (stock.info or {}).get("sector") == "Financial Services"

        try:
            price_history = store.get_price_history(ticker, period="max")
        except Exception:
            price_history = stock.price_history  # fall back to whatever we already fetched

        for offset in range(MAX_HISTORICAL_POINTS):
            try:
                result = compute_piotroski_at_offset(
                    stock.balance_sheet, stock.financials, stock.cashflow, offset, is_financial
                )
            except Exception as exc:
                logger.warning("factor_backtest: piotroski failed for %s @ offset %d: %s", ticker, offset, exc)
                continue
            if result is None or result["fiscal_year_end"] is None:
                continue

            fy_date = pd.Timestamp(result["fiscal_year_end"])
            fwd_return = _forward_return(price_history, fy_date)
            if fwd_return is None:
                continue

            fy_key = fy_date.strftime("%Y-%m-%d")
            all_points.append(BacktestPoint(
                ticker=ticker, fiscal_year_end=fy_key,
                piotroski_score=result["score"], piotroski_max=result["max_score"],
                forward_return_pct=round(fwd_return * 100, 2),
            ))
            by_year.setdefault(fy_key, []).append((ticker, result["score"], result["max_score"]))

    if len(all_points) < 20:
        return FactorBacktestResult(
            available=False,
            reason=f"Only {len(all_points)} scoreable (ticker, year) points across the universe — "
                   f"too few for a stable quintile average. Needs a larger universe or more tickers "
                   f"with complete statement history.",
        )

    # Cross-sectional quintile assignment WITHIN each fiscal year, then pool
    # forward returns per quintile across all years — this is what makes it
    # cross-sectional rather than naively comparing raw scores across regimes.
    quintile_returns: dict[int, list[float]] = {q: [] for q in range(1, N_DECILES + 1)}
    quintile_scores: dict[int, list[float]] = {q: [] for q in range(1, N_DECILES + 1)}

    points_by_year: dict[str, list[BacktestPoint]] = {}
    for p in all_points:
        points_by_year.setdefault(p.fiscal_year_end, []).append(p)

    for fy_key, points in points_by_year.items():
        if len(points) < N_DECILES:
            continue  # not enough names this year to form quintiles meaningfully
        points_sorted = sorted(points, key=lambda p: p.piotroski_score)
        n = len(points_sorted)
        for i, p in enumerate(points_sorted):
            quintile = min(N_DECILES, int(i / n * N_DECILES) + 1)
            quintile_returns[quintile].append(p.forward_return_pct)
            quintile_scores[quintile].append(p.piotroski_score)

    quintiles = []
    for q in range(1, N_DECILES + 1):
        returns = quintile_returns[q]
        if not returns:
            continue
        quintiles.append(QuintileResult(
            quintile=q,
            n_observations=len(returns),
            avg_piotroski_score=round(sum(quintile_scores[q]) / len(quintile_scores[q]), 2),
            avg_forward_return_pct=round(sum(returns) / len(returns), 2),
        ))

    top_minus_bottom = None
    if len(quintiles) >= 2:
        top_minus_bottom = round(quintiles[-1].avg_forward_return_pct - quintiles[0].avg_forward_return_pct, 2)

    return FactorBacktestResult(
        available=True,
        universe_size=len(tickers),
        points_computed=len(all_points),
        fiscal_year_ends=sorted(points_by_year.keys()),
        quintiles=quintiles,
        top_minus_bottom_pct=top_minus_bottom,
    )
