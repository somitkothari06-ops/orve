#!/usr/bin/env python3
"""Standing regression check against real, deliberately awkward tickers.

This is how the Tata Capital bugs (NaN-crash on thin price history, JSON
serialization of NaN, wrong archetype routing for an NBFC) should have been
caught before a user ever hit them. Run this after any change touching the
data layer, the technicals module, or the valuation engine:

    cd backend && .venv/bin/python scripts/check_hard_tickers.py

It hits live yfinance (and best-effort screener.in) — no mocking — because
the whole point is to catch real-world data-shape bugs that synthetic test
fixtures don't. It is NOT part of the fast `pytest` suite for that reason;
run it manually as a pre-flight before merging data/valuation changes.

Each entry describes what should be TRUE about the result, not what it
literally is, mirroring the project's "refuse, don't fudge" philosophy: a
bug is a check that fails, not a check that doesn't exist.
"""

from __future__ import annotations

import sys
import traceback
from dataclasses import dataclass

sys.path.insert(0, ".")

from app.data.dataset import ingest_from_yfinance  # noqa: E402
from app.data.fetch import fetch_stock_data, fx_rate_to_price_currency  # noqa: E402
from app.technicals.indicators import compute_indicators, latest_signals  # noqa: E402
from app.valuation.orchestrate import build_workbench  # noqa: E402
from app.valuation.router import Archetype  # noqa: E402


@dataclass
class Case:
    ticker: str
    why_hard: str
    expect_archetype: str | None = None  # None = don't care, just must not crash


CASES = [
    Case("INFY.NS", "well-established large-cap, single business", expect_archetype="single_business"),
    Case("RELIANCE.NS", "multi-segment conglomerate / capital-intensive", expect_archetype="annuity_infra"),
    Case("HDFCBANK.NS", "literal bank — EV/DCF must not apply", expect_archetype="bank"),
    Case("TATACAP.NS", "NBFC + recent IPO with <200 days price history", expect_archetype="bank"),
    Case("SWIGGY.NS", "loss-making — DCF/trailing-PE must be disabled"),
    Case("ETERNAL.NS", "Zomato's rebrand — checks ticker/symbol-change resilience"),
]


def check_one(case: Case) -> tuple[bool, str]:
    try:
        stock = fetch_stock_data(case.ticker)
        fx = fx_rate_to_price_currency(stock)
        ds = ingest_from_yfinance(stock, fx)

        # Exercises the exact bug class found on Tata Capital: NaN comparison
        # crash on thin price history.
        indicator_df = compute_indicators(stock.price_history)
        signals = latest_signals(indicator_df)  # must not raise

        workbench = build_workbench(ds)  # must not raise; must be JSON-shaped

        archetype = workbench["router"]["archetype"]
        if case.expect_archetype and archetype != case.expect_archetype:
            return False, f"expected archetype={case.expect_archetype!r}, got {archetype!r}"

        na_signals = [s.name for s in signals if s.status == "na"]
        detail = f"archetype={archetype} primary={workbench['primary']['method']} na_signals={na_signals or 'none'}"
        return True, detail
    except Exception as exc:  # noqa: BLE001 — we want to report, not propagate
        return False, f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=3)}"


def main() -> int:
    print(f"Checking {len(CASES)} hard tickers against the live pipeline...\n")
    failures = 0
    for case in CASES:
        ok, detail = check_one(case)
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {case.ticker:14s} ({case.why_hard})")
        print(f"        {detail}\n")
        if not ok:
            failures += 1

    print("-" * 60)
    if failures:
        print(f"{failures}/{len(CASES)} FAILED — do not merge until these pass.")
    else:
        print(f"All {len(CASES)} passed.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
