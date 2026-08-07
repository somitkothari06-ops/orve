"""Delisting/exit history — what happened to stocks that stopped trading.

Honest scoping (read before extending or using this module's output):
  Our `corporate_actions` table currently only records SPLIT events — no
  merger, buyback, or acquisition data exists anywhere in our own database.
  That means we CANNOT reliably distinguish a stock that disappeared because
  it was acquired at a premium (a good outcome for holders) from one that
  was delisted for cause after a genuine collapse (a bad outcome). Building
  a "collapse rate" number that silently lumps both together would be
  actively misleading — worse than not having the feature at all.

  So this module deliberately does NOT claim a "collapse rate." It reports
  the one thing we can say with confidence from price data alone: for every
  stock that stopped trading, what did its price actually do in the run-up
  to its last trade. A stock priced within 20% of its 24-month high on its
  last trading day almost certainly wasn't a distress delisting (fits the
  acquired/voluntary-exit pattern); one down 80%+ almost certainly was. The
  broad middle ground is genuinely ambiguous and reported as such — bucketed
  as "unclear," not silently folded into either extreme.

  A real merger/buyback classifier would need corporate-actions data we
  don't have yet (see PROJECT_ARSENAL/DATA_INDEPENDENCE_SPEC.md Phase 4 —
  this is exactly the kind of gap that phase is meant to eventually close).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# A symbol counts as "disappeared" once its last trade is this many days
# before the dataset's own most recent date — long enough to exclude a
# stock that's merely on a trading halt or a brief suspension.
MIN_GAP_DAYS = 180

# Trajectory buckets, based on the last trade's price relative to the peak
# close in the preceding 24 months. Thresholds are a judgment call, stated
# explicitly rather than hidden in a magic number.
BUCKET_THRESHOLDS = [
    ("likely_voluntary_exit", 0.80),   # last price within 20% of the 24mo peak
    ("moderate_decline", 0.50),        # last price 20-50% below the 24mo peak
    ("severe_decline", 0.20),          # last price 50-80% below the 24mo peak
    ("near_total_loss", 0.0),          # last price 80%+ below the 24mo peak
]


@dataclass
class DelistedStock:
    isin: str
    symbol: str
    last_trade_date: str
    peak_price_24mo: float
    last_price: float
    decline_from_peak_pct: float
    bucket: str


@dataclass
class DelistingAnalysis:
    available: bool
    dataset_max_date: str | None = None
    total_disappeared: int = 0
    bucket_counts: dict[str, int] = field(default_factory=dict)
    stocks: list[DelistedStock] = field(default_factory=list)
    reason: str | None = None


def _bucket_for(decline_pct: float) -> str:
    """decline_pct is positive (e.g. 65.0 means 65% below peak)."""
    ratio_of_peak_remaining = 1 - decline_pct / 100
    for name, threshold in BUCKET_THRESHOLDS:
        if ratio_of_peak_remaining >= threshold:
            return name
    return "near_total_loss"


def find_delisted_stocks(min_gap_days: int = MIN_GAP_DAYS, limit: int = 500) -> DelistingAnalysis:
    """Query our own eod_prices for every ISIN whose last trade is materially
    before the dataset's current end, then characterize each one's final
    24-month price trajectory. Read-only, local market_data.db — this is an
    analytical batch query, not meant to run per page-load."""
    from app.data import store

    conn = store.connect()
    try:
        row = conn.execute("SELECT MAX(trade_date) FROM eod_prices").fetchone()
        dataset_max_date = row[0] if row else None
        if not dataset_max_date:
            return DelistingAnalysis(available=False, reason="No price data ingested yet.")

        # One row per ISIN: its last trade date and a representative symbol
        # (most recent symbol on record — a company can rename before exiting).
        candidates = conn.execute(
            """
            SELECT isin, symbol, MAX(trade_date) as last_date
            FROM eod_prices
            GROUP BY isin
            HAVING last_date < date(?, ?)
            ORDER BY last_date DESC
            LIMIT ?
            """,
            (dataset_max_date, f"-{min_gap_days} days", limit * 3),  # over-fetch: some will be excluded below
        ).fetchall()

        stocks: list[DelistedStock] = []
        bucket_counts: dict[str, int] = {}

        for isin, symbol, last_date in candidates:
            if len(stocks) >= limit:
                break

            # ISIN-change guard: if the SAME symbol has ANY other ISIN trading
            # more recently than this one's last_date, the company didn't
            # disappear — it continued under a new ISIN (a real event we hit
            # live testing this: KOTAKBANK shows two ISINs, the older one's
            # last trade in Jan 2026 while the newer one trades through the
            # dataset's current end — without this guard, Kotak Mahindra Bank,
            # a large actively-traded company, would be mislabeled "delisted").
            successor = conn.execute(
                "SELECT 1 FROM eod_prices WHERE symbol = ? AND isin != ? AND trade_date > ? LIMIT 1",
                (symbol, isin, last_date),
            ).fetchone()
            if successor:
                continue
            # 24-month window ending at the last trade.
            window_rows = conn.execute(
                """
                SELECT trade_date, close FROM eod_prices
                WHERE isin = ? AND trade_date <= ? AND trade_date >= date(?, '-730 days')
                ORDER BY trade_date
                """,
                (isin, last_date, last_date),
            ).fetchall()
            if len(window_rows) < 20:
                continue  # too little history to characterize a "peak" meaningfully

            closes = [r[1] for r in window_rows if r[1] is not None and r[1] > 0]
            if not closes:
                continue
            peak = max(closes)
            last_price = closes[-1]
            if peak <= 0:
                continue

            decline_pct = round((1 - last_price / peak) * 100, 1)
            bucket = _bucket_for(decline_pct)
            bucket_counts[bucket] = bucket_counts.get(bucket, 0) + 1

            stocks.append(DelistedStock(
                isin=isin, symbol=symbol, last_trade_date=last_date,
                peak_price_24mo=round(peak, 2), last_price=round(last_price, 2),
                decline_from_peak_pct=decline_pct, bucket=bucket,
            ))

        return DelistingAnalysis(
            available=True,
            dataset_max_date=dataset_max_date,
            total_disappeared=len(stocks),
            bucket_counts=bucket_counts,
            stocks=stocks,
        )
    except Exception as exc:
        logger.warning("delisting_analysis failed: %s", exc)
        return DelistingAnalysis(available=False, reason=f"Computation error: {exc}")
    finally:
        conn.close()
