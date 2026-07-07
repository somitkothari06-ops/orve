"""Split/bonus price adjustment (Spec 3, Phase 2, Task 2.5).

Bhavcopy prices are UNADJUSTED. yfinance's `auto_adjust=True` was silently
doing split/bonus adjustment for us; if we don't replicate it, every chart
across a split shows a fake crash (a 2:1 split halves the raw price on the
ex-date, and RSI/MACD would read that as a signal).

This module reconstructs a continuous adjusted series from the raw `eod_prices`
rows and the `corporate_actions` table:

  adjusted(d) = raw(d) / cumfactor(d)
  cumfactor(d) = product of the price-adjustment factor of every SPLIT/BONUS
                 whose ex_date is strictly AFTER d.

So on/after the most recent split cumfactor == 1 (adjusted == raw), and prices
before a 2:1 split are divided by 2 to line up with the post-split level.

We match yfinance's auto_adjust behaviour: SPLITS and BONUSES adjust price;
DIVIDENDS do NOT (per spec); RIGHTS are stored but deliberately NOT auto-
adjusted (ratio math differs — v1 flags them instead); BUYBACKs never adjust.
Volume is scaled UP by cumfactor, mirroring yfinance.

This module is the price layer's immune system — see the golden tests.
"""

from __future__ import annotations

import pandas as pd

# Action types that move the raw price and must be adjusted out.
_ADJUSTING = {"SPLIT", "BONUS"}


def action_factor(action_type: str, ratio_num: float | None, ratio_den: float | None) -> float:
    """Price-adjustment multiple for one corporate action.

    * SPLIT: face value RS `num` -> RS `den` means each share becomes num/den
      shares, so the price divides by num/den. factor = num/den.
      (A "2:1 split" is stored num=2, den=1 -> factor 2.)
    * BONUS `a:b` (a free shares per b held) is stored num=a, den=b; holdings
      grow by (a+b)/b, so factor = (a+b)/b. (Bonus 1:1 -> num=1,den=1 -> 2.)

    Returns 1.0 (no-op) for non-adjusting actions or unusable ratios.
    """
    at = (action_type or "").strip().upper()
    if at not in _ADJUSTING:
        return 1.0
    if not ratio_num or not ratio_den or ratio_num <= 0 or ratio_den <= 0:
        return 1.0
    if at == "SPLIT":
        return ratio_num / ratio_den
    return (ratio_num + ratio_den) / ratio_den  # BONUS


def _load_actions(conn, isin: str) -> list[tuple[str, float]]:
    """Return [(ex_date_iso, factor)] for adjusting actions of this ISIN,
    compounding same-day actions (split AND bonus on one ex-date multiply).

    Cross-source dedup: the SAME corporate event can be recorded twice — Yahoo
    folds a 1:1 bonus into its splits column as SPLIT 2.0, while the exchange
    feed records it as BONUS 1:1. Compounding both would double-count (×4
    instead of ×2). Rule: on any ex-date where an exchange-sourced action
    exists, YFINANCE rows for that date are ignored; Yahoo rows are used only
    when they're the sole source for that date.
    """
    rows = conn.execute(
        "SELECT ex_date, action_type, ratio_num, ratio_den, source FROM corporate_actions "
        "WHERE isin = ? AND action_type IN ('SPLIT','BONUS')",
        (isin,),
    ).fetchall()
    grouped: dict[str, list[tuple]] = {}
    for ex_date, atype, num, den, source in rows:
        grouped.setdefault(ex_date, []).append((atype, num, den, source))
    by_date: dict[str, float] = {}
    for ex_date, acts in grouped.items():
        exchange_acts = [a for a in acts if (a[3] or "").upper() != "YFINANCE"]
        use = exchange_acts if exchange_acts else acts
        f_total = 1.0
        for atype, num, den, _src in use:
            f_total *= action_factor(atype, num, den)
        if f_total != 1.0:
            by_date[ex_date] = f_total
    return sorted(by_date.items())


def adjusted_history(conn, isin: str, start: str | None = None) -> pd.DataFrame:
    """Return an adjusted OHLCV DataFrame for `isin` from market_data.db.

    Columns Open/High/Low/Close/Volume with a DatetimeIndex named 'Date'
    (matching the shape yfinance.history() produced). `start` optionally filters
    to trade_date >= start (ISO). Empty DataFrame if there are no rows.
    """
    q = ("SELECT trade_date, open, high, low, close, volume FROM eod_prices "
         "WHERE isin = ?")
    params: list = [isin]
    if start:
        q += " AND trade_date >= ?"
        params.append(start)
    q += " ORDER BY trade_date"
    rows = conn.execute(q, params).fetchall()
    if not rows:
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])

    df = pd.DataFrame(rows, columns=["Date", "Open", "High", "Low", "Close", "Volume"])
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.set_index("Date").sort_index()

    actions = _load_actions(conn, isin)  # [(ex_date, factor)] ascending
    if actions:
        # cumfactor(d) = product of factors with ex_date > d. Build per row.
        ex_dates = [pd.to_datetime(d) for d, _ in actions]
        factors = [f for _, f in actions]
        cum = pd.Series(1.0, index=df.index)
        for ex, f in zip(ex_dates, factors):
            # every row strictly before the ex-date is divided by this factor
            cum.loc[df.index < ex] *= f
        for col in ("Open", "High", "Low", "Close"):
            df[col] = df[col] / cum
        df["Volume"] = df["Volume"] * cum

    return df
