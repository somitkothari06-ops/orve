"""Factor lens — genuine Piotroski F-Score (9-signal) + Magic Formula rank,
computed from the same statements forensic_score.py already reads.

score.py's `_financial_health_check` is Piotroski-INSPIRED (profit/CFO
positive, YoY growth, ROE, D/E, upside-to-fair-value) but is not the actual
9-signal test — it's missing asset-turnover trend, gross-margin trend,
share-dilution check, and current-ratio trend, and it adds things (ROE
threshold, upside-to-fair-value) that aren't part of Piotroski's formula at
all. This module is the real thing, kept separate so the existing health
check is untouched.

Why this is a genuinely different lens, not a duplicate: ORVE's core
valuation is DISCRETIONARY — the user's own assumptions ARE the forecast
(explicit project philosophy). Piotroski/Magic Formula are the opposite
epistemic frame: a purely MECHANICAL, rules-based screen with zero
discretion. Showing both side by side is a legitimate independent
cross-check, matching the "cross-checks" pattern already used elsewhere
(DCF vs multiples, etc.) — not redundant with the DCF-centric main score.

Piotroski F-Score (Piotroski 2000) — 9 binary signals, each worth 1 point:
  Profitability (4): ROA > 0 · CFO > 0 · ΔROA > 0 YoY · CFO > Net Income (accrual quality)
  Leverage/Liquidity (3): Δ long-term debt/assets ≤ 0 · Δ current ratio > 0 ·
                           no new shares issued (no dilution)
  Operating efficiency (2): Δ gross margin > 0 · Δ asset turnover > 0
Score 8-9 = strong, 0-2 = weak (Piotroski's own bands).

Magic Formula (Greenblatt, "The Little Book That Beats the Market") ranks
by combining Earnings Yield (EBIT/Enterprise Value) and Return on Capital
(EBIT/(Net Working Capital + Net Fixed Assets)) — we don't have the full
universe here to produce a percentile rank, so we report the two raw
components plus a rough combined-rank placeholder note; a true percentile
rank needs the peer_universe run alongside it (left as a documented
limitation rather than a fabricated percentile).

Financials and REITs/banks are EXCLUDED from Magic Formula (Greenblatt's own
exclusion — capital structure makes ROC/EY meaningless for them) and flagged
skip on Piotroski's leverage signals where they don't apply either.
"""

from __future__ import annotations

import logging

import pandas as pd

from app.intelligence.forensic_score import _latest, _prev, _safe_div

logger = logging.getLogger(__name__)


def compute_piotroski(balance_sheet: pd.DataFrame, financials: pd.DataFrame,
                       cashflow: pd.DataFrame, is_financial: bool = False) -> dict:
    signals: dict[str, bool | None] = {}

    total_assets_now = _latest(balance_sheet, "Total Assets")
    total_assets_prev = _prev(balance_sheet, "Total Assets")
    net_income_now = _latest(financials, "Net Income")
    net_income_prev = _prev(financials, "Net Income")
    cfo_now = _latest(cashflow, "Operating Cash Flow", "Cash Flow From Continuing Operating Activities")
    lt_debt_now = _latest(balance_sheet, "Long Term Debt", "Long Term Debt And Capital Lease Obligation")
    lt_debt_prev = _prev(balance_sheet, "Long Term Debt", "Long Term Debt And Capital Lease Obligation")
    current_assets_now = _latest(balance_sheet, "Current Assets", "Total Current Assets")
    current_assets_prev = _prev(balance_sheet, "Current Assets", "Total Current Assets")
    current_liabilities_now = _latest(balance_sheet, "Current Liabilities", "Total Current Liabilities")
    current_liabilities_prev = _prev(balance_sheet, "Current Liabilities", "Total Current Liabilities")
    shares_now = _latest(balance_sheet, "Share Issued", "Ordinary Shares Number")
    shares_prev = _prev(balance_sheet, "Share Issued", "Ordinary Shares Number")
    sales_now = _latest(financials, "Total Revenue")
    sales_prev = _prev(financials, "Total Revenue")
    cogs_now = _latest(financials, "Cost Of Revenue", "Reconciled Cost Of Revenue")
    cogs_prev = _prev(financials, "Cost Of Revenue", "Reconciled Cost Of Revenue")

    roa_now = _safe_div(net_income_now, total_assets_now)
    roa_prev = _safe_div(net_income_prev, total_assets_prev)

    signals["roa_positive"] = None if roa_now is None else roa_now > 0
    signals["cfo_positive"] = None if cfo_now is None else cfo_now > 0
    signals["roa_improving"] = None if (roa_now is None or roa_prev is None) else roa_now > roa_prev
    signals["accrual_quality"] = (
        None if (cfo_now is None or net_income_now is None) else cfo_now > net_income_now
    )

    if is_financial:
        # Leverage/liquidity signals don't mean the same thing for a bank/NBFC —
        # rising "debt" is the business (deposits/borrowings fund the loan book).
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
        return {
            "available": False,
            "reason": f"Only {len(scored)}/9 Piotroski signals computable",
            "signals": signals,
        }

    score = sum(1 for v in scored.values() if v)
    max_score = len(scored)
    # Scale to Piotroski's canonical 9-point band even when a signal or two was
    # skipped (financial institutions skip 2 by design) — proportional, not a
    # silent zero-fill, and always shown alongside max_score for honesty.
    scaled = round(score / max_score * 9, 1) if max_score else None

    return {
        "available": True,
        "score": score,
        "max_score": max_score,
        "scaled_to_9": scaled,
        "band": "strong" if scaled is not None and scaled >= 7 else "weak" if scaled is not None and scaled <= 2 else "moderate",
        "signals": signals,
        "partial": max_score < 9,
    }


def compute_magic_formula(info: dict, balance_sheet: pd.DataFrame, financials: pd.DataFrame,
                           is_financial: bool = False, fx: float = 1.0) -> dict:
    """fx converts financial-STATEMENT-currency figures (EBIT, balance sheet
    lines) into price-currency, matching fetch.fx_rate_to_price_currency's
    convention. Some tickers (e.g. INFY.NS) report price in INR but P&L/
    balance-sheet in USD — mixing them unconverted silently produces an
    earnings yield off by the FX rate (caught testing against real INFY
    data: 0.001 instead of the correct ~0.04 before this fix)."""
    if is_financial:
        return {"available": False, "reason": "Magic Formula excludes financials/utilities by design (Greenblatt) — ROC/EY aren't meaningful for their capital structure"}

    ebit_raw = _latest(financials, "EBIT", "Operating Income")
    market_cap = info.get("marketCap")  # already in price currency
    total_debt = info.get("totalDebt") or 0  # already in price currency
    cash = info.get("totalCash") or (_latest(balance_sheet, "Cash And Cash Equivalents") or 0) * fx

    if ebit_raw is None or market_cap is None:
        return {"available": False, "reason": "EBIT or market cap unavailable"}

    ebit = ebit_raw * fx
    enterprise_value = market_cap + total_debt - cash
    if enterprise_value <= 0:
        return {"available": False, "reason": "Non-positive enterprise value"}
    earnings_yield = ebit / enterprise_value

    net_working_capital = _safe_div(
        (_latest(balance_sheet, "Current Assets", "Total Current Assets") or 0) -
        (_latest(balance_sheet, "Current Liabilities", "Total Current Liabilities") or 0),
        1,
    )
    if net_working_capital is not None:
        net_working_capital *= fx
    net_fixed_assets = _latest(balance_sheet, "Net PPE")
    if net_fixed_assets is not None:
        net_fixed_assets *= fx

    if net_working_capital is None or net_fixed_assets is None:
        return {
            "available": True,
            "earnings_yield": round(earnings_yield, 3),
            "return_on_capital": None,
            "note": "Return on Capital unavailable (missing working-capital or fixed-asset data) — "
                    "Earnings Yield alone shown, not a substitute for the combined rank.",
        }

    invested_capital = net_working_capital + net_fixed_assets
    if invested_capital <= 0:
        return {
            "available": True,
            "earnings_yield": round(earnings_yield, 3),
            "return_on_capital": None,
            "note": "Return on Capital undefined (non-positive invested capital)",
        }

    roc = ebit / invested_capital
    return {
        "available": True,
        "earnings_yield": round(earnings_yield, 3),
        "return_on_capital": round(roc, 3),
        "note": "Percentile rank needs a peer universe run alongside this ticker — "
                "raw components shown, not a fabricated rank against an unseen universe.",
    }


def compute_factor_score(stock, is_financial: bool = False, fx: float = 1.0) -> dict:
    """Entry point — same never-raises discipline as forensic_score.py.
    fx: financial-statement-currency -> price-currency rate (pass the same
    value routes.py already computes via fetch.fx_rate_to_price_currency)."""
    try:
        piotroski = compute_piotroski(stock.balance_sheet, stock.financials, stock.cashflow, is_financial)
    except Exception as exc:
        logger.warning("Piotroski F-Score failed for %s: %s", stock.ticker, exc)
        piotroski = {"available": False, "reason": "Computation error"}

    try:
        magic_formula = compute_magic_formula(stock.info or {}, stock.balance_sheet, stock.financials, is_financial, fx=fx)
    except Exception as exc:
        logger.warning("Magic Formula failed for %s: %s", stock.ticker, exc)
        magic_formula = {"available": False, "reason": "Computation error"}

    return {"piotroski": piotroski, "magic_formula": magic_formula}
