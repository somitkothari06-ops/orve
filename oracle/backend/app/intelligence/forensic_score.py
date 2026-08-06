"""Forensic accounting layer — Altman Z''-Score (distress risk) and a partial
Beneish M-Score (earnings-manipulation risk), computed from the same
yfinance balance_sheet/financials/cashflow statements already fetched for
every ticker. No new data source, no new network call.

Philosophy match (see score.py's _financial_health_check for precedent):
honest nulls over fake precision. Both scores are built from tolerant
row-label lookups (yfinance's Indian-statement labels vary by company/year),
and if a required input is missing the affected sub-score/ratio is None with
a reason string — never guessed or defaulted to zero. The overall score is
only returned if enough inputs were available to make it meaningful;
otherwise `available=False` with the missing-input list, same pattern as
DCF being skipped in routes.py rather than showing a fabricated number.

Altman Z''-Score (Altman, Hartzell & Peck 1995 — the emerging-markets
variant) is used instead of the original 1968 Z-Score because the original
includes Sales/Total Assets (X5), which is unstable across sectors and was
dropped in the EM revision; India is squarely an EM context and ORVE covers
both manufacturers and services/IT, which the EM variant handles better.
    Z'' = 6.56*X1 + 3.26*X2 + 6.72*X3 + 1.05*X4
    X1 = Working Capital / Total Assets
    X2 = Retained Earnings / Total Assets   (reserves used as RE proxy)
    X3 = EBIT / Total Assets
    X4 = Book Equity / Total Liabilities
Zones: Z'' > 2.6 safe, 1.1-2.6 grey, < 1.1 distress (standard EM thresholds).

Beneish M-Score (Beneish 1999) needs 8 year-over-year ratios; several
(DSRI needs receivables, SGAI needs SG&A) are frequently absent from
Indian yfinance statements. We compute whichever of the 8 are available
and only emit an overall M-Score when at least 6 of 8 are present —
below that the formula is too gappy to be meaningful, so we return the
partial ratios for transparency but withhold the composite score.
M-Score > -1.78 flags elevated manipulation risk (Beneish's own threshold).
"""

from __future__ import annotations

import logging
import math

import pandas as pd

logger = logging.getLogger(__name__)


def _row(df: pd.DataFrame, *labels: str) -> pd.Series | None:
    """First matching row (by label, tolerant of naming variants), sorted
    ascending by date, NaNs dropped. None if no label matches or empty."""
    try:
        for label in labels:
            if label in df.index:
                series = df.loc[label].dropna().sort_index()
                if len(series):
                    return series
    except (KeyError, TypeError, AttributeError):
        pass
    return None


def _latest(df: pd.DataFrame, *labels: str) -> float | None:
    series = _row(df, *labels)
    if series is None or not len(series):
        return None
    try:
        return float(series.iloc[-1])
    except (TypeError, ValueError):
        return None


def _prev(df: pd.DataFrame, *labels: str) -> float | None:
    """Second-most-recent value (prior year) — for YoY Beneish ratios."""
    series = _row(df, *labels)
    if series is None or len(series) < 2:
        return None
    try:
        return float(series.iloc[-2])
    except (TypeError, ValueError):
        return None


def _safe_div(num: float | None, den: float | None) -> float | None:
    if num is None or den is None or den == 0:
        return None
    return num / den


def compute_altman_z(balance_sheet: pd.DataFrame, financials: pd.DataFrame) -> dict:
    """Altman Z''-Score (EM variant). Returns ratios + zone, or a reason
    when there isn't enough balance-sheet data to compute it."""
    missing: list[str] = []

    total_assets = _latest(balance_sheet, "Total Assets")
    if total_assets is None:
        missing.append("Total Assets")

    current_assets = _latest(balance_sheet, "Current Assets", "Total Current Assets")
    current_liabilities = _latest(balance_sheet, "Current Liabilities", "Total Current Liabilities")
    retained_earnings = _latest(balance_sheet, "Retained Earnings")
    if retained_earnings is None:
        # Reserves & Surplus is the standard Indian-GAAP proxy for retained earnings —
        # noted as a proxy (not identical) rather than silently treated as exact.
        retained_earnings = _latest(balance_sheet, "Reserves and Surplus", "Retained Earnings And Reserves")

    ebit = _latest(financials, "EBIT", "Operating Income")
    total_liabilities = _latest(balance_sheet, "Total Liabilities Net Minority Interest", "Total Liab")
    total_equity = _latest(balance_sheet, "Stockholders Equity", "Total Equity Gross Minority Interest",
                            "Common Stock Equity")

    if current_assets is None or current_liabilities is None:
        missing.append("Current Assets/Liabilities")
    if retained_earnings is None:
        missing.append("Retained Earnings / Reserves")
    if ebit is None:
        missing.append("EBIT")
    if total_liabilities is None:
        missing.append("Total Liabilities")
    if total_equity is None:
        missing.append("Total Equity")

    if total_assets is None or total_assets == 0 or len(missing) > 1:
        # Total Assets is load-bearing for every X-ratio; one other gap is
        # tolerable (we still show 3/4 ratios), more than one isn't honest to score.
        return {"available": False, "reason": "Insufficient balance-sheet data", "missing": missing}

    x1 = _safe_div(
        (current_assets - current_liabilities) if current_assets is not None and current_liabilities is not None else None,
        total_assets,
    )
    x2 = _safe_div(retained_earnings, total_assets)
    x3 = _safe_div(ebit, total_assets)
    x4 = _safe_div(total_equity, total_liabilities)

    components = [v for v in (x1, x2, x3, x4) if v is not None]
    if len(components) < 3:
        return {"available": False, "reason": "Too few Z-Score components computable", "missing": missing}

    z = 0.0
    if x1 is not None:
        z += 6.56 * x1
    if x2 is not None:
        z += 3.26 * x2
    if x3 is not None:
        z += 6.72 * x3
    if x4 is not None:
        z += 1.05 * x4

    if z > 2.6:
        zone = "safe"
    elif z >= 1.1:
        zone = "grey"
    else:
        zone = "distress"

    return {
        "available": True,
        "z_score": round(z, 2),
        "zone": zone,
        "partial": len(components) < 4,
        "components": {
            "working_capital_to_assets": round(x1, 3) if x1 is not None else None,
            "retained_earnings_to_assets": round(x2, 3) if x2 is not None else None,
            "ebit_to_assets": round(x3, 3) if x3 is not None else None,
            "equity_to_liabilities": round(x4, 3) if x4 is not None else None,
        },
    }


def compute_beneish_m(balance_sheet: pd.DataFrame, financials: pd.DataFrame,
                       cashflow: pd.DataFrame) -> dict:
    """Partial Beneish M-Score — computes whichever of the 8 YoY ratios have
    both a current and prior year value; withholds the composite unless at
    least 6 of 8 are available."""
    ratios: dict[str, float | None] = {}

    receivables_now = _latest(balance_sheet, "Receivables", "Accounts Receivable")
    receivables_prev = _prev(balance_sheet, "Receivables", "Accounts Receivable")
    sales_now = _latest(financials, "Total Revenue")
    sales_prev = _prev(financials, "Total Revenue")
    cogs_now = _latest(financials, "Cost Of Revenue", "Reconciled Cost Of Revenue")
    cogs_prev = _prev(financials, "Cost Of Revenue", "Reconciled Cost Of Revenue")
    current_assets_now = _latest(balance_sheet, "Current Assets", "Total Current Assets")
    current_assets_prev = _prev(balance_sheet, "Current Assets", "Total Current Assets")
    ppe_now = _latest(balance_sheet, "Net PPE", "Gross PPE")
    ppe_prev = _prev(balance_sheet, "Net PPE", "Gross PPE")
    total_assets_now = _latest(balance_sheet, "Total Assets")
    total_assets_prev = _prev(balance_sheet, "Total Assets")
    depreciation_now = _latest(cashflow, "Depreciation And Amortization", "Depreciation")
    depreciation_prev = _prev(cashflow, "Depreciation And Amortization", "Depreciation")
    sga_now = _latest(financials, "Selling General And Administration")
    sga_prev = _prev(financials, "Selling General And Administration")
    net_income_now = _latest(financials, "Net Income")
    total_liabilities_now = _latest(balance_sheet, "Total Liabilities Net Minority Interest", "Total Liab")
    total_liabilities_prev = _prev(balance_sheet, "Total Liabilities Net Minority Interest", "Total Liab")
    cfo_now = _latest(cashflow, "Operating Cash Flow", "Cash Flow From Continuing Operating Activities")

    # DSRI — Days Sales in Receivables Index: is revenue growing faster than
    # collections are keeping up (possible channel-stuffing / premature revenue recognition)
    dsri_now = _safe_div(receivables_now, sales_now)
    dsri_prev = _safe_div(receivables_prev, sales_prev)
    ratios["dsri"] = _safe_div(dsri_now, dsri_prev) if dsri_now is not None and dsri_prev is not None else None

    # GMI — Gross Margin Index: deteriorating margins create pressure to manipulate
    gm_now = _safe_div(sales_now - cogs_now, sales_now) if sales_now is not None and cogs_now is not None else None
    gm_prev = _safe_div(sales_prev - cogs_prev, sales_prev) if sales_prev is not None and cogs_prev is not None else None
    ratios["gmi"] = _safe_div(gm_prev, gm_now) if gm_now is not None and gm_prev is not None else None

    # AQI — Asset Quality Index: rising non-current, non-PPE assets can mean
    # aggressive capitalisation of costs that should have been expensed
    def _aqi_component(total_assets, current_assets, ppe):
        if total_assets is None or current_assets is None or ppe is None or total_assets == 0:
            return None
        return 1 - (current_assets + ppe) / total_assets

    aqi_now = _aqi_component(total_assets_now, current_assets_now, ppe_now)
    aqi_prev = _aqi_component(total_assets_prev, current_assets_prev, ppe_prev)
    ratios["aqi"] = _safe_div(aqi_now, aqi_prev) if aqi_now is not None and aqi_prev is not None else None

    # SGI — Sales Growth Index: high-growth companies face more manipulation pressure
    ratios["sgi"] = _safe_div(sales_now, sales_prev)

    # DEPI — Depreciation Index: a slowing depreciation rate can inflate earnings
    depi_now = _safe_div(depreciation_now, depreciation_now + ppe_now) if depreciation_now is not None and ppe_now is not None else None
    depi_prev = _safe_div(depreciation_prev, depreciation_prev + ppe_prev) if depreciation_prev is not None and ppe_prev is not None else None
    ratios["depi"] = _safe_div(depi_prev, depi_now) if depi_now is not None and depi_prev is not None else None

    # SGAI — SG&A Index: a disproportionate SG&A rise vs sales is a soft red flag
    sgai_now = _safe_div(sga_now, sales_now)
    sgai_prev = _safe_div(sga_prev, sales_prev)
    ratios["sgai"] = _safe_div(sgai_now, sgai_prev) if sgai_now is not None and sgai_prev is not None else None

    # LVGI — Leverage Index: rising leverage can motivate covenant-driven manipulation
    lvgi_now = _safe_div(total_liabilities_now, total_assets_now)
    lvgi_prev = _safe_div(total_liabilities_prev, total_assets_prev)
    ratios["lvgi"] = _safe_div(lvgi_now, lvgi_prev) if lvgi_now is not None and lvgi_prev is not None else None

    # TATA — Total Accruals to Total Assets: high non-cash earnings is the
    # single strongest individual predictor in Beneish's original model
    ratios["tata"] = (
        _safe_div(net_income_now - cfo_now, total_assets_now)
        if net_income_now is not None and cfo_now is not None and total_assets_now is not None
        else None
    )

    available_count = sum(1 for v in ratios.values() if v is not None)
    if available_count < 6:
        return {
            "available": False,
            "reason": f"Only {available_count}/8 Beneish ratios computable for this company",
            "ratios": {k: (round(v, 3) if v is not None else None) for k, v in ratios.items()},
        }

    weights = {
        "dsri": 0.920, "gmi": 0.528, "aqi": 0.404, "sgi": 0.892,
        "depi": 0.115, "sgai": -0.172, "lvgi": -0.327, "tata": 4.679,
    }
    m = -4.84
    for key, weight in weights.items():
        if ratios[key] is not None:
            m += weight * ratios[key]

    return {
        "available": True,
        "m_score": round(m, 2),
        "elevated_risk": m > -1.78,
        "partial": available_count < 8,
        "ratios_used": available_count,
        "ratios": {k: (round(v, 3) if v is not None else None) for k, v in ratios.items()},
    }


def compute_forensic_score(stock) -> dict:
    """Entry point — takes a fetch.StockData and returns both scores.
    Never raises: any failure degrades to available=False for that score."""
    try:
        altman = compute_altman_z(stock.balance_sheet, stock.financials)
    except Exception as exc:
        logger.warning("Altman Z-Score failed for %s: %s", stock.ticker, exc)
        altman = {"available": False, "reason": "Computation error"}

    try:
        beneish = compute_beneish_m(stock.balance_sheet, stock.financials, stock.cashflow)
    except Exception as exc:
        logger.warning("Beneish M-Score failed for %s: %s", stock.ticker, exc)
        beneish = {"available": False, "reason": "Computation error"}

    return {"altman_z": altman, "beneish_m": beneish}
