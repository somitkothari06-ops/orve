"""Earnings Calendar + Surprise Tracker.

Data source: yfinance `earnings_dates` — returns up to 25 rows (1 future + 24 past).
Each row: EPS Estimate, Reported EPS, Surprise(%).

What we compute and return:
- next_earnings: date, eps_estimate, days_away
- history: last 8 quarters — date, eps_est, reported_eps, surprise_pct, beat (bool)
- streak: consecutive beat/miss count from most recent quarter
- beat_rate: % of quarters beaten in the history window
- avg_surprise_pct: mean surprise % across history (positive = systematic beater)
- trend: "improving", "deteriorating", or "stable" — direction of last 4 surprises

Edge cases:
- No earnings data at all → all fields None, reason set
- Reported EPS is NaN (quarter not yet reported) → excluded from history
- yfinance sometimes returns duplicate rows for the same quarter → deduplicated by date
- EPS Estimate can be 0 (rare) → surprise_pct kept as-is from yfinance; don't recompute
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

import yfinance as yf

logger = logging.getLogger(__name__)


def _days_away(dt) -> int | None:
    """Days from today until `dt`. Negative if in the past."""
    try:
        now = datetime.now(timezone.utc)
        if hasattr(dt, "tzinfo") and dt.tzinfo is None:
            from datetime import timezone as tz
            dt = dt.replace(tzinfo=tz.utc)
        return (dt - now).days
    except Exception:
        return None


def _streak(beats: list[bool]) -> dict:
    """Return {direction, count} for the current consecutive run from index 0."""
    if not beats:
        return {"direction": None, "count": 0}
    direction = "beat" if beats[0] else "miss"
    count = 0
    for b in beats:
        if (b and direction == "beat") or (not b and direction == "miss"):
            count += 1
        else:
            break
    return {"direction": direction, "count": count}


def _trend(surprises: list[float]) -> str:
    """Direction of surprise trend across last 4 quarters.

    Uses simple linear regression slope on up to 4 data points.
    "improving" = slope > 0.5pp per quarter, "deteriorating" = slope < -0.5pp, else "stable".
    """
    data = [s for s in surprises[:4] if s is not None]
    if len(data) < 2:
        return "stable"
    n = len(data)
    xs = list(range(n))
    x_mean = sum(xs) / n
    y_mean = sum(data) / n
    num = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, data))
    den = sum((x - x_mean) ** 2 for x in xs)
    if den == 0:
        return "stable"
    slope = num / den
    if slope > 0.5:
        return "improving"
    if slope < -0.5:
        return "deteriorating"
    return "stable"


def _screener_earnings_fallback(ticker: str) -> dict | None:
    """Build an earnings view from screener.in quarterly results when yfinance
    has no earnings_dates (rate-limited on Render). Reports ACTUAL EPS and
    YoY growth per quarter — screener has no analyst estimates, so there is no
    beat/miss/surprise. Returns None if screener also has nothing."""
    if not ticker.upper().endswith((".NS", ".BO")):
        return None
    try:
        from app.data.screener import get_quarterly_earnings
        quarters = get_quarterly_earnings(ticker)
    except Exception:
        return None
    rows = [q for q in quarters if q.get("eps") is not None]
    if len(rows) < 2:
        return None

    # Build history newest→oldest, with YoY growth (same quarter, 4 back)
    history = []
    n = len(rows)
    for idx in range(n - 1, -1, -1):
        q = rows[idx]
        yoy = None
        if idx - 4 >= 0:
            prev = rows[idx - 4].get("eps")
            if prev and prev != 0:
                yoy = round((q["eps"] - prev) / abs(prev) * 100, 1)
        history.append({
            "date": q["period"],
            "eps_estimate": None,       # screener has no analyst estimates
            "reported_eps": q["eps"],
            "surprise_pct": None,
            "growth_yoy_pct": yoy,
            "beat": None,
        })
        if len(history) >= 8:
            break

    growths = [h["growth_yoy_pct"] for h in history if h["growth_yoy_pct"] is not None]
    avg_growth = round(sum(growths) / len(growths), 1) if growths else None
    return {
        "source": "screener",
        "next_earnings": None,
        "history": history,
        "streak": None,
        "beat_rate": None,
        "avg_surprise_pct": None,
        "avg_growth_yoy_pct": avg_growth,
        "trend": _trend(growths) if len(growths) >= 2 else "stable",
        "analyst_view": None,
        "no_data_reason": None,
    }


def build_earnings_tracker(ticker: str) -> dict:
    """Return earnings calendar + surprise analysis for the given NSE ticker."""
    _empty = {
        "next_earnings": None, "history": [], "streak": None, "beat_rate": None,
        "avg_surprise_pct": None, "trend": None,
        "no_data_reason": "No earnings data available for this stock",
    }
    try:
        from app.data.fetch import _YF_SESSION
        ed = yf.Ticker(ticker, session=_YF_SESSION).earnings_dates
    except Exception as e:
        logger.warning("earnings_dates fetch failed for %s: %s", ticker, e)
        ed = None

    if ed is None or ed.empty:
        # yfinance has nothing — try screener quarterly results
        fallback = _screener_earnings_fallback(ticker)
        return fallback if fallback is not None else _empty

    # ── Split into future (not yet reported) and past ──────────────────────────
    now = datetime.now(timezone.utc)
    future_rows = []
    past_rows = []

    # Deduplicate by date (keep first occurrence — yfinance sometimes dupes)
    seen_dates: set[str] = set()
    for dt, row in ed.iterrows():
        date_key = str(dt.date())
        if date_key in seen_dates:
            continue
        seen_dates.add(date_key)

        reported = row.get("Reported EPS")
        is_reported = reported is not None and str(reported) != "nan"

        if not is_reported:
            future_rows.append((dt, row))
        else:
            past_rows.append((dt, row))

    # ── Next earnings ───────────────────────────────────────────────────────────
    next_earnings = None
    if future_rows:
        next_dt, next_row = future_rows[0]
        eps_est = next_row.get("EPS Estimate")
        next_earnings = {
            "date": str(next_dt.date()),
            "eps_estimate": round(float(eps_est), 2) if eps_est is not None and str(eps_est) != "nan" else None,
            "days_away": _days_away(next_dt),
        }

    # ── History (last 8 reported quarters) ─────────────────────────────────────
    history = []
    for dt, row in past_rows[:8]:
        eps_est = row.get("EPS Estimate")
        reported = row.get("Reported EPS")
        surprise = row.get("Surprise(%)")

        eps_est_f = round(float(eps_est), 2) if eps_est is not None and str(eps_est) != "nan" else None
        reported_f = round(float(reported), 2) if reported is not None and str(reported) != "nan" else None
        surprise_f = round(float(surprise), 2) if surprise is not None and str(surprise) != "nan" else None

        beat = None
        if surprise_f is not None:
            beat = surprise_f > 0

        history.append({
            "date": str(dt.date()),
            "eps_estimate": eps_est_f,
            "reported_eps": reported_f,
            "surprise_pct": surprise_f,
            "beat": beat,
        })

    # ── Aggregates ──────────────────────────────────────────────────────────────
    beats = [h["beat"] for h in history if h["beat"] is not None]
    surprises = [h["surprise_pct"] for h in history if h["surprise_pct"] is not None]

    beat_rate = round(sum(beats) / len(beats) * 100, 1) if beats else None
    avg_surprise = round(sum(surprises) / len(surprises), 2) if surprises else None
    streak_info = _streak(beats) if beats else None
    trend = _trend(surprises) if len(surprises) >= 2 else "stable"

    # ── Analyst recommendations + price targets ─────────────────────────────────
    analyst_view = _build_analyst_view(ticker)

    return {
        "next_earnings": next_earnings,
        "history": history,
        "streak": streak_info,
        "beat_rate": beat_rate,
        "avg_surprise_pct": avg_surprise,
        "trend": trend,
        "analyst_view": analyst_view,
        "no_data_reason": None,
    }


def _build_analyst_view(ticker: str) -> dict | None:
    """Fetch analyst recommendations and price targets from yfinance.

    Returns:
      total_analysts, buy_count, hold_count, sell_count, consensus (string),
      price_targets: {current, mean, high, low, median, upside_pct}
    """
    try:
        t = yf.Ticker(ticker)
        recs = t.recommendations
        targets = t.analyst_price_targets or {}

        # Recommendations: use current month (period "0m")
        rec_row = None
        if recs is not None and not recs.empty:
            current = recs[recs["period"] == "0m"]
            if not current.empty:
                rec_row = current.iloc[0]

        if rec_row is None and (not targets or not targets.get("current")):
            return None

        buy_count = hold_count = sell_count = total = 0
        if rec_row is not None:
            strong_buy = int(rec_row.get("strongBuy", 0) or 0)
            buy        = int(rec_row.get("buy", 0) or 0)
            hold       = int(rec_row.get("hold", 0) or 0)
            sell       = int(rec_row.get("sell", 0) or 0)
            strong_sell = int(rec_row.get("strongSell", 0) or 0)
            buy_count  = strong_buy + buy
            hold_count = hold
            sell_count = sell + strong_sell
            total      = buy_count + hold_count + sell_count

        # Derive consensus label
        if total > 0:
            buy_pct = buy_count / total
            sell_pct = sell_count / total
            if buy_pct >= 0.60:
                consensus = "Strong Buy"
            elif buy_pct >= 0.40:
                consensus = "Buy"
            elif sell_pct >= 0.40:
                consensus = "Sell"
            elif sell_pct >= 0.20:
                consensus = "Underperform"
            else:
                consensus = "Hold"
        else:
            consensus = None

        # Price targets
        current_price = targets.get("current")
        mean_target   = targets.get("mean")
        upside_pct = None
        if current_price and mean_target and current_price > 0:
            upside_pct = round((mean_target - current_price) / current_price * 100, 1)

        price_targets = {
            "current":    round(current_price, 2) if current_price else None,
            "mean":       round(mean_target, 2) if mean_target else None,
            "high":       round(targets["high"], 2) if targets.get("high") else None,
            "low":        round(targets["low"], 2) if targets.get("low") else None,
            "median":     round(targets["median"], 2) if targets.get("median") else None,
            "upside_pct": upside_pct,
        }

        return {
            "total_analysts": total,
            "buy_count":  buy_count,
            "hold_count": hold_count,
            "sell_count": sell_count,
            "consensus":  consensus,
            "price_targets": price_targets,
        }
    except Exception as e:
        logger.warning("analyst_view fetch failed for %s: %s", ticker, e)
        return None
