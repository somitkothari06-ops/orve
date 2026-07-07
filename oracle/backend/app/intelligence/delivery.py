"""Delivery-signal intelligence (ORVE Engine premium feature #1).

Delivery % = the share of a day's traded volume that was actually taken to
demat (real ownership change), vs. intraday/speculative churn that squares off
by close. It's published by NSE in the security-wise delivery report and is now
in our own `eod_prices` (yfinance and most free tools never had it).

The signal reads *conviction behind a price move*:

  * price rising on ELEVATED delivery   -> ACCUMULATION  (real buyers, conviction)
  * price falling on ELEVATED delivery   -> DISTRIBUTION  (real holders exiting)
  * price rising on SUPPRESSED delivery  -> SPECULATIVE    (froth — intraday/F&O churn, weak hands)
  * otherwise                            -> QUIET / ACTIVE INTEREST

"Elevated"/"suppressed" is judged against the stock's OWN recent baseline (some
names always deliver 80%, others 20%), not an absolute cutoff — so the signal
means the same thing across very different stocks.

Descriptive only — it states what the tape shows, never "buy/sell" (SEBI-safe).
"""

from __future__ import annotations

from dataclasses import dataclass, asdict

# windows in trading days
_RECENT = 20
_BASELINE = 40           # the ~40 days before the recent window
_MIN_DELIV_DAYS = 15     # need at least this many delivery points to say anything

# thresholds
_ELEVATED = 1.15         # recent delivery >= 1.15x its baseline
_SUPPRESSED = 0.85       # recent delivery <= 0.85x its baseline
_TREND_PCT = 3.0         # +/-3% over the window counts as up/down, else flat
_SPIKE = 1.6             # latest day's delivery >= 1.6x recent avg = a spike


@dataclass
class DeliverySignal:
    signal: str          # ACCUMULATION | DISTRIBUTION | SPECULATIVE | ACTIVE_INTEREST | QUIET | INSUFFICIENT
    tone: str            # green | red | warn | neutral
    headline: str
    detail: str
    recent_delivery_pct: float | None = None
    baseline_delivery_pct: float | None = None
    price_trend_pct: float | None = None
    spike: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _mean(xs: list[float]) -> float | None:
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def compute_delivery_signal(rows: list[tuple]) -> DeliverySignal:
    """`rows` = [(trade_date, close, delivery_pct)] ascending by date.
    Pure function — DB-connected wrapper is `signal_for` below."""
    rows = [r for r in rows if r[1] is not None]  # need a close
    if len(rows) < _RECENT + 5:
        return DeliverySignal("INSUFFICIENT", "neutral",
                              "Not enough history", "Need more trading days to read delivery.")

    recent = rows[-_RECENT:]
    baseline = rows[-(_RECENT + _BASELINE):-_RECENT]

    recent_deliv = _mean([r[2] for r in recent])
    base_deliv = _mean([r[2] for r in baseline]) or recent_deliv
    deliv_days = sum(1 for r in rows[-(_RECENT + _BASELINE):] if r[2] is not None)

    if recent_deliv is None or deliv_days < _MIN_DELIV_DAYS:
        return DeliverySignal("INSUFFICIENT", "neutral",
                              "Delivery data unavailable",
                              "Delivery % isn't published for this stock/period yet.")

    first_close = recent[0][1]
    last_close = recent[-1][1]
    trend = (last_close / first_close - 1) * 100 if first_close else 0.0

    ratio = recent_deliv / base_deliv if base_deliv else 1.0
    elevated = ratio >= _ELEVATED
    suppressed = ratio <= _SUPPRESSED
    up = trend >= _TREND_PCT
    down = trend <= -_TREND_PCT

    latest_deliv = recent[-1][2]
    spike = latest_deliv is not None and recent_deliv and latest_deliv >= recent_deliv * _SPIKE

    d = f"Delivery {recent_deliv:.0f}% vs its {base_deliv:.0f}% norm; price {trend:+.1f}% over ~{_RECENT} sessions."

    if elevated and up:
        sig = DeliverySignal("ACCUMULATION", "green",
                             "Accumulation — conviction behind the move",
                             "Rising price backed by above-normal delivery: buyers are taking "
                             "delivery, not just trading. " + d)
    elif elevated and down:
        sig = DeliverySignal("DISTRIBUTION", "red",
                             "Distribution — real selling, not just churn",
                             "Falling price on above-normal delivery: holders are exiting in the "
                             "cash market, not squaring off intraday. " + d)
    elif suppressed and up:
        sig = DeliverySignal("SPECULATIVE", "warn",
                             "Speculative rally — thin delivery",
                             "Price up but delivery below its norm: the move is driven by "
                             "intraday/derivative churn, not committed buying. Weak hands. " + d)
    elif elevated:
        sig = DeliverySignal("ACTIVE_INTEREST", "neutral",
                             "Elevated delivery — someone's active",
                             "Above-normal delivery without a clear price trend: accumulation or "
                             "distribution building quietly. Worth watching. " + d)
    else:
        sig = DeliverySignal("QUIET", "neutral",
                             "Quiet — delivery in line with norm",
                             "Nothing unusual in delivery vs the stock's baseline. " + d)

    sig.recent_delivery_pct = round(recent_deliv, 1)
    sig.baseline_delivery_pct = round(base_deliv, 1)
    sig.price_trend_pct = round(trend, 1)
    sig.spike = bool(spike)
    if spike:
        sig.detail += f" Note: latest session's delivery ({latest_deliv:.0f}%) is a sharp spike."
    return sig


def signal_for(isin: str, conn=None) -> DeliverySignal:
    """Compute the delivery signal for an ISIN from market_data.db."""
    from app.data import store
    own = conn is None
    if own:
        conn = store.connect()
    try:
        rows = conn.execute(
            "SELECT trade_date, close, delivery_pct FROM eod_prices "
            "WHERE isin = ? ORDER BY trade_date DESC LIMIT ?",
            (isin, _RECENT + _BASELINE + 10),
        ).fetchall()
        rows.reverse()  # ascending
        return compute_delivery_signal(rows)
    finally:
        if own:
            conn.close()
