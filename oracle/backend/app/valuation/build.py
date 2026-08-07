"""Glue: turn raw StockData into DCFAssumptions and a MultiplesSnapshot.

Isolated here so the FX-currency reconciliation (financial statements can
be reported in a different currency than the price, e.g. USD financials
for an INR-priced `.NS` listing) is applied in exactly one place.

Screener fallback: when yfinance cashflow/financials are empty (rate-limited
on Render's shared IPs), build_dcf_assumptions() accepts a screener
financials_raw dict and derives FCF from CFO + capex (CFI). This keeps the
DCF running with real data instead of crashing or returning garbage.
"""

import logging

from app.data.fetch import StockData, fx_rate_to_price_currency, latest_price
from app.valuation.dcf import DCFAssumptions
from app.valuation.multiples import MultiplesSnapshot, compute_multiples

logger = logging.getLogger(__name__)

CR = 1e7  # screener.in Crore → rupees


def _fcf_from_screener(fin: dict) -> float | None:
    """Derive a normalised FCF baseline from screener.in CFO + CFI series.

    Uses the median of available (CFO + CFI) years rather than just the latest
    to smooth out lumpy capex years. Returns None if insufficient data.
    """
    cfo_s = fin.get("cfo_series") or []
    cfi_s = fin.get("cfi_series") or []
    pairs = [
        (cfo, cfi)
        for cfo, cfi in zip(cfo_s, cfi_s)
        if cfo is not None and cfi is not None
    ]
    if not pairs:
        # Fall back to latest-year scalars
        cfo = fin.get("cfo_cr")
        cfi = fin.get("cfi_cr")
        if cfo is not None and cfi is not None:
            return (cfo + cfi) * CR
        return None

    fcfs = sorted((cfo + cfi) * CR for cfo, cfi in pairs)
    # Median — robust to one-off big-capex or one-off windfall years
    n = len(fcfs)
    if n % 2 == 1:
        return fcfs[n // 2]
    return (fcfs[n // 2 - 1] + fcfs[n // 2]) / 2


def build_dcf_assumptions(
    stock: StockData,
    initial_growth_rate: float = 0.10,
    terminal_growth_rate: float = 0.04,
    wacc: float = 0.11,
    projection_years: int = 5,
    screener_financials: dict | None = None,
) -> DCFAssumptions:
    fx = fx_rate_to_price_currency(stock)

    # ── FCF ──────────────────────────────────────────────────────────────────
    fcf0 = None
    try:
        fcf_series = stock.cashflow.loc["Free Cash Flow"].dropna()
        if not fcf_series.empty:
            fcf0 = float(fcf_series.iloc[0]) * fx
    except (KeyError, Exception):
        pass

    if fcf0 is None and screener_financials:
        screener_fcf = _fcf_from_screener(screener_financials)
        if screener_fcf is not None:
            fcf0 = screener_fcf
            logger.info("DCF: using screener.in FCF fallback for %s (fcf0=%.0f)", stock.ticker, fcf0)

    if fcf0 is None:
        raise ValueError(f"No Free Cash Flow data available for {stock.ticker!r}")
    if fcf0 < 0:
        raise ValueError(
            f"Negative FCF ({fcf0:,.0f}) for {stock.ticker!r} — "
            "DCF is unreliable for companies burning cash or financial institutions "
            "whose investing outflows reflect the business model, not capex"
        )

    # ── Shares outstanding ───────────────────────────────────────────────────
    shares_outstanding = stock.info.get("sharesOutstanding")
    if not shares_outstanding:
        market_cap = stock.info.get("marketCap")
        price = latest_price(stock)
        if market_cap and price:
            # Both marketCap and price are already in price-currency (from
            # stock.info) — no fx conversion belongs here. fx converts
            # financial-STATEMENT-currency figures (FCF, debt, cash below)
            # into price-currency; applying it here silently distorted the
            # share count whenever price and statement currency differ
            # (e.g. INR price / USD financials), understating shares by
            # a factor of fx and inflating DCF fair value per share by the
            # same factor. Caught in a math audit, not from a user report.
            shares_outstanding = market_cap / price
        else:
            raise ValueError(f"No shares outstanding figure available for {stock.ticker!r}")

    # ── Net debt ─────────────────────────────────────────────────────────────
    total_debt = (stock.info.get("totalDebt") or 0) * fx
    # info.totalCash is frequently None for Indian tickers even when debt is
    # present; fall back to the balance-sheet cash line so cash-rich, debt-free
    # names (INFY/TCS/most IT & FMCG) aren't systematically undervalued by the
    # net-debt subtraction.
    _cash_raw = stock.info.get("totalCash")
    if not _cash_raw:
        try:
            bs = stock.balance_sheet
            for _label in ("Cash And Cash Equivalents",
                           "Cash Cash Equivalents And Short Term Investments",
                           "Cash And Short Term Investments"):
                if _label in bs.index:
                    _s = bs.loc[_label].dropna()
                    if len(_s):
                        _cash_raw = float(_s.sort_index().iloc[-1])
                        break
        except (KeyError, TypeError, IndexError, AttributeError):
            pass
    total_cash = (_cash_raw or 0) * fx
    # Screener fallback for debt when yfinance info is empty
    if total_debt == 0 and screener_financials:
        borrowings = screener_financials.get("borrowings_cr")
        if borrowings:
            total_debt = borrowings * CR
    net_debt = total_debt - total_cash

    return DCFAssumptions(
        fcf0=fcf0,
        initial_growth_rate=initial_growth_rate,
        terminal_growth_rate=terminal_growth_rate,
        wacc=wacc,
        projection_years=projection_years,
        net_debt=net_debt,
        shares_outstanding=shares_outstanding,
    )


def build_multiples_snapshot(stock: StockData) -> MultiplesSnapshot:
    book_value_per_share = stock.info.get("bookValue")
    return compute_multiples(stock.price_history, stock.info, book_value_per_share)


def current_price(stock: StockData) -> float:
    return latest_price(stock)
