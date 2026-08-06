"""Price-validation harness (Spec 3, Phase 2 acceptance gate).

Before flipping the app to serve prices from our own market_data.db
(ORVE_PRICES_FROM_DB=1), we must prove the DB series matches the vendor within
tolerance — otherwise we'd ship wrong numbers. This compares our
split-adjusted history against yfinance's auto-adjusted history on overlapping
dates and reports the worst percentage gap per ticker.

Run it (on a machine with the data + network):
    python -m app.data.validate INFY.NS TCS.NS RELIANCE.NS ...
    python -m app.data.validate            # a built-in diverse sample

Pass tolerance with --pct (default 1.0). Exit code is non-zero if any ticker
exceeds tolerance, so it doubles as a CI/pre-flip gate.
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# A deliberately diverse default set: large caps, a recent split, a bank, a
# mid cap. Extend freely — more coverage is better before the flip.
DEFAULT_SAMPLE = [
    "INFY.NS", "TCS.NS", "RELIANCE.NS", "HDFCBANK.NS", "ITC.NS",
    "SBIN.NS", "TATAMOTORS.NS", "WIPRO.NS", "BHARTIARTL.NS", "ICICIBANK.NS",
]


@dataclass
class TickerCheck:
    ticker: str
    overlap_days: int
    max_pct_diff: float | None
    ok: bool
    note: str = ""


def _pct_diff_series(ours, theirs) -> tuple[int, float | None]:
    """Align two Close series on their common dates and return
    (overlap_days, max_abs_pct_diff). None if no overlap."""
    import pandas as pd  # local import so the module loads without pandas in trivial paths
    a = ours["Close"].copy()
    b = theirs["Close"].copy()
    a_idx = pd.to_datetime(a.index)
    b_idx = pd.to_datetime(b.index)
    # yfinance returns a tz-aware index (exchange local time); our DB series is
    # tz-naive. Strip tz before normalize() — comparing naive vs aware raises,
    # and normalize() alone doesn't drop tz-awareness.
    if a_idx.tz is not None:
        a_idx = a_idx.tz_localize(None)
    if b_idx.tz is not None:
        b_idx = b_idx.tz_localize(None)
    a.index = a_idx.normalize()
    b.index = b_idx.normalize()
    joined = pd.concat([a.rename("ours"), b.rename("theirs")], axis=1).dropna()
    if joined.empty:
        return (0, None)
    diff = (joined["ours"] / joined["theirs"] - 1.0).abs() * 100.0
    return (len(joined), float(diff.max()))


def validate_ticker(ticker: str, *, tolerance_pct: float, get_ours, get_theirs) -> TickerCheck:
    try:
        ours = get_ours(ticker)
        if ours is None or ours.empty:
            return TickerCheck(ticker, 0, None, False, "no DB data")
        theirs = get_theirs(ticker)
        if theirs is None or theirs.empty:
            return TickerCheck(ticker, 0, None, False, "no vendor data")
        n, worst = _pct_diff_series(ours, theirs)
        if n == 0 or worst is None:
            return TickerCheck(ticker, 0, None, False, "no overlapping dates")
        return TickerCheck(ticker, n, worst, worst <= tolerance_pct)
    except Exception as exc:  # noqa: BLE001
        return TickerCheck(ticker, 0, None, False, f"error: {exc}")


def validate(tickers: list[str], *, tolerance_pct: float = 1.0, period: str = "2y",
             get_ours=None, get_theirs=None) -> list[TickerCheck]:
    """Validate each ticker's DB-adjusted history against yfinance."""
    if get_ours is None:
        from app.data import store

        def get_ours(t):  # noqa: E306
            conn = store.connect()
            try:
                isin = store.resolve_isin(t, conn)
                if not isin:
                    return None
                return store.adjusted_history(isin, conn=conn)
            finally:
                conn.close()
    if get_theirs is None:
        from app.data import fetch

        def get_theirs(t):  # noqa: E306
            # auto_adjust=False on purpose: Yahoo's plain Close is split-adjusted
            # but NOT dividend-adjusted — exactly the convention our
            # adjusted_history produces. Comparing against auto_adjust=True
            # (dividend-adjusted) would falsely fail every dividend payer.
            return fetch.price_history(t, period, use_session=True, auto_adjust=False)

    return [validate_ticker(t, tolerance_pct=tolerance_pct, get_ours=get_ours, get_theirs=get_theirs)
            for t in tickers]


def _print_report(results: list[TickerCheck], tolerance_pct: float) -> bool:
    print(f"\n{'TICKER':<16}{'OVERLAP':>9}{'MAX DIFF':>11}   RESULT")
    print("-" * 52)
    all_ok = True
    for r in results:
        diff = f"{r.max_pct_diff:.2f}%" if r.max_pct_diff is not None else "—"
        verdict = "OK" if r.ok else ("FAIL" if r.max_pct_diff is not None else r.note or "SKIP")
        if not r.ok:
            all_ok = False
        print(f"{r.ticker:<16}{r.overlap_days:>9}{diff:>11}   {verdict}")
    passed = sum(1 for r in results if r.ok)
    print("-" * 52)
    print(f"{passed}/{len(results)} within {tolerance_pct}%  →  "
          f"{'SAFE TO FLIP (ORVE_PRICES_FROM_DB=1)' if all_ok else 'NOT YET — investigate the failures above'}\n")
    return all_ok


def main(argv: list[str] | None = None) -> int:  # pragma: no cover
    logging.basicConfig(level=logging.WARNING)
    ap = argparse.ArgumentParser(description="Validate DB prices vs yfinance before the flip")
    ap.add_argument("tickers", nargs="*", help="tickers (default: a diverse sample)")
    ap.add_argument("--pct", type=float, default=1.0, help="tolerance %% (default 1.0)")
    ap.add_argument("--period", default="2y", help="comparison window (default 2y)")
    args = ap.parse_args(argv)
    tickers = args.tickers or DEFAULT_SAMPLE
    results = validate(tickers, tolerance_pct=args.pct, period=args.period)
    return 0 if _print_report(results, args.pct) else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
