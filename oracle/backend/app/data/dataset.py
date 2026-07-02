"""Ingest raw yfinance data into a typed, canonical CompanyDataset (§4).

This is the single boundary where messy provider data becomes ORVE's clean,
provenance-tagged, INR-absolute-rupee figures. Every statement figure is
FX-converted from financialCurrency to the price currency (§4.2); per-share
market figures (price, EPS) are already in the price currency. Missing fields
become MISSING datums, never zeros (§4.9).

The ingest function reads a StockData object (already fetched from yfinance);
the mapping logic is pure and unit-testable with a synthetic StockData.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

from app.data.canonical import FXRate, ShareCount, compute_net_debt, confidence_score, reconcile
from app.data.contract import (
    Datum,
    Unit,
    computed_datum,
    filing_datum,
    market_datum,
    missing,
)


def _row(df: pd.DataFrame, *names: str) -> float | None:
    """First matching row's most-recent value from a yfinance statement frame,
    or None if absent. Statement frames have line items as the index and period
    columns sorted most-recent-first."""
    if df is None or df.empty:
        return None
    for name in names:
        if name in df.index:
            series = df.loc[name].dropna()
            if not series.empty:
                return float(series.iloc[0])
    return None


def _statement_as_of(df: pd.DataFrame, fallback: date) -> date:
    if df is not None and not df.empty:
        try:
            return pd.Timestamp(df.columns[0]).date()
        except Exception:
            pass
    return fallback


@dataclass
class CompanyDataset:
    """Canonical, typed inputs the valuation engine consumes. Every money
    Datum is INR absolute rupees; per-share datums are INR per share."""

    ticker: str
    company_name: str
    price_currency: str
    financial_currency: str
    fx: FXRate
    basis: str  # "consolidated" | "standalone"
    sector: str | None
    industry: str | None

    price: Datum
    market_cap: Datum
    shares: ShareCount

    revenue: Datum
    ebitda: Datum
    ebit: Datum
    pat: Datum
    depreciation_amortisation: Datum
    capex: Datum
    fcf: Datum

    borrowings_ex_leases: Datum
    lease_liabilities: Datum
    cash: Datum
    current_investments: Datum
    equity_book_value: Datum

    trailing_eps: Datum
    book_value_per_share: Datum
    dividend_per_share: Datum
    return_on_equity: Datum

    reconciliations: list
    confidence: float

    # Best-effort screener.in additions (Phase 3 §3) — None when not fetched
    # (e.g. screener disabled, or the scrape failed and degraded gracefully).
    screener_roce: Datum | None = None
    screener_promoter_pct: Datum | None = None
    screener_fii_pct: Datum | None = None
    screener_dii_pct: Datum | None = None
    screener_public_pct: Datum | None = None
    screener_unavailable_reason: str | None = None

    @property
    def is_loss_maker(self) -> bool:
        """A name is loss-making for valuation purposes when PAT is negative or
        FCF is missing/non-positive — DCF and trailing-PE then do not apply."""
        pat_loss = (not self.pat.is_missing) and self.pat.value < 0
        fcf_unusable = self.fcf.is_missing or (self.fcf.value is not None and self.fcf.value <= 0)
        return pat_loss or fcf_unusable

    def to_dict(self) -> dict:
        money = (
            "price", "market_cap", "revenue", "ebitda", "ebit", "pat",
            "depreciation_amortisation", "capex", "fcf", "borrowings_ex_leases",
            "lease_liabilities", "cash", "current_investments", "equity_book_value",
            "trailing_eps", "book_value_per_share", "dividend_per_share", "return_on_equity",
        )
        return {
            "ticker": self.ticker,
            "company_name": self.company_name,
            "price_currency": self.price_currency,
            "financial_currency": self.financial_currency,
            "fx": {"pair": f"{self.fx.from_ccy}{self.fx.to_ccy}", "rate": self.fx.rate, "as_of": self.fx.as_of.isoformat()},
            "basis": self.basis,
            "sector": self.sector,
            "industry": self.industry,
            "is_loss_maker": self.is_loss_maker,
            "shares": {"diluted_weighted": self.shares.diluted_weighted, "basic": self.shares.basic},
            "figures": {name: getattr(self, name).to_dict() for name in money},
            "reconciliations": [r.to_dict() for r in self.reconciliations],
            "confidence": self.confidence,
            "screener": {
                "available": self.screener_roce is not None,
                "unavailable_reason": self.screener_unavailable_reason,
                "roce": self.screener_roce.to_dict() if self.screener_roce else None,
                "promoter_holding_pct": self.screener_promoter_pct.to_dict() if self.screener_promoter_pct else None,
                "fii_holding_pct": self.screener_fii_pct.to_dict() if self.screener_fii_pct else None,
                "dii_holding_pct": self.screener_dii_pct.to_dict() if self.screener_dii_pct else None,
                "public_holding_pct": self.screener_public_pct.to_dict() if self.screener_public_pct else None,
            },
        }


def ingest_from_yfinance(stock, fx_rate: float) -> CompanyDataset:
    """Build a CompanyDataset from a fetched StockData. `fx_rate` converts
    financialCurrency → price currency (1.0 when they match)."""
    info = stock.info or {}
    price_ccy = info.get("currency", "INR")
    fin_ccy = info.get("financialCurrency", price_ccy)

    price_as_of = stock.price_history.index[-1].date() if not stock.price_history.empty else date.today()
    fin_as_of = _statement_as_of(stock.financials, price_as_of)
    bs_as_of = _statement_as_of(stock.balance_sheet, price_as_of)
    cf_as_of = _statement_as_of(stock.cashflow, price_as_of)

    fx = FXRate(fin_ccy, price_ccy, fx_rate, price_as_of)

    def stmt(value: float | None, label: str, as_of: date, unit: Unit = Unit.INR) -> Datum:
        """A statement figure, FX-converted to price currency. Filing-sourced,
        so it stays a company claim until cross-checked."""
        if value is None:
            return missing(label, "not present in statements", unit, as_of)
        return filing_datum(value * fx_rate, label, unit, as_of)

    # --- market figures (already in price currency) ---
    price = market_datum(float(stock.price_history["Close"].iloc[-1]) if not stock.price_history.empty else None, "price", Unit.PER_SHARE, price_as_of)
    market_cap = market_datum(info.get("marketCap"), "market_cap", Unit.INR, price_as_of)
    trailing_eps = market_datum(info.get("trailingEps"), "trailing_eps", Unit.PER_SHARE, price_as_of)
    book_value_per_share = market_datum(info.get("bookValue"), "book_value_per_share", Unit.PER_SHARE, price_as_of)
    dividend_per_share = market_datum(info.get("dividendRate"), "dividend_per_share", Unit.PER_SHARE, price_as_of)
    roe_val = info.get("returnOnEquity")
    return_on_equity = market_datum(roe_val, "return_on_equity", Unit.RATIO, price_as_of) if roe_val is not None else missing("return_on_equity", "not reported", Unit.RATIO, price_as_of)

    shares = ShareCount(
        diluted_weighted=_row(stock.financials, "Diluted Average Shares") or info.get("sharesOutstanding"),
        basic=_row(stock.financials, "Basic Average Shares") or info.get("sharesOutstanding"),
    )

    # --- statement figures (FX-converted) ---
    revenue = stmt(_row(stock.financials, "Total Revenue", "Operating Revenue"), "revenue", fin_as_of)
    ebitda = stmt(_row(stock.financials, "EBITDA", "Normalized EBITDA") or info.get("ebitda"), "ebitda", fin_as_of)
    ebit = stmt(_row(stock.financials, "EBIT", "Operating Income"), "ebit", fin_as_of)
    pat = stmt(_row(stock.financials, "Net Income", "Net Income From Continuing Operation Net Minority Interest"), "pat", fin_as_of)
    d_a = stmt(_row(stock.cashflow, "Depreciation And Amortization", "Depreciation Amortization Depletion"), "depreciation_amortisation", cf_as_of)
    capex = stmt(_row(stock.cashflow, "Capital Expenditure"), "capex", cf_as_of)
    fcf = stmt(_row(stock.cashflow, "Free Cash Flow"), "fcf", cf_as_of)

    total_debt = _row(stock.balance_sheet, "Total Debt")
    leases = _row(stock.balance_sheet, "Capital Lease Obligations") or 0.0
    borrowings_ex = (total_debt - leases) if total_debt is not None else None
    borrowings_ex_leases = stmt(borrowings_ex, "borrowings_ex_leases", bs_as_of)
    lease_liabilities = stmt(leases, "lease_liabilities", bs_as_of)
    cash = stmt(_row(stock.balance_sheet, "Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments") or info.get("totalCash"), "cash", bs_as_of)
    current_investments = stmt(_row(stock.balance_sheet, "Other Short Term Investments"), "current_investments", bs_as_of)
    equity_book_value = stmt(_row(stock.balance_sheet, "Common Stock Equity", "Stockholders Equity"), "equity_book_value", bs_as_of)

    # --- reconciliation (§4.8): market cap should tie to price × shares ---
    reconciliations = []
    if not market_cap.is_missing and not price.is_missing and shares.basic:
        implied = price.value * shares.basic
        reconciliations.append(reconcile("market_cap vs price×shares", market_cap.value, implied, tolerance_pct=5.0))

    # --- reconciliation (Phase 3 §2.2): cash-flow movement self-tie ---
    # "Changes In Cash" should equal End minus Beginning cash position (net of any
    # FX translation effect on cash), from the SAME statement already fetched —
    # no new network call. A break here means the statement itself doesn't add up.
    changes_in_cash = _row(stock.cashflow, "Changes In Cash")
    end_cash = _row(stock.cashflow, "End Cash Position")
    begin_cash = _row(stock.cashflow, "Beginning Cash Position")
    fx_effect = _row(stock.cashflow, "Effect Of Exchange Rate Changes") or 0.0
    if changes_in_cash is not None and end_cash is not None and begin_cash is not None:
        reconciliations.append(
            reconcile("cash-flow movement self-tie", changes_in_cash, end_cash - begin_cash - fx_effect, tolerance_pct=2.0)
        )

    # --- reconciliation (§4.8): TTM (the annual figure's latest column, which
    # for a name reporting recently is effectively trailing-twelve-months)
    # should tie to the sum of the four most recent quarters. Needs the
    # quarterly statement (a second yfinance call, same source, fetched
    # alongside the rest in fetch.py) — degrades to "not checked" rather than
    # failing the ingest if quarterly data isn't available for this ticker. ---
    quarterly_revenue_sum = None
    qf = stock.quarterly_financials
    if qf is not None and not qf.empty and "Total Revenue" in qf.index:
        quarterly_vals = qf.loc["Total Revenue"].dropna()
        if len(quarterly_vals) >= 4:
            quarterly_revenue_sum = float(quarterly_vals.iloc[:4].sum()) * fx_rate
    if quarterly_revenue_sum is not None and not revenue.is_missing:
        reconciliations.append(
            reconcile("TTM revenue vs trailing 4 quarters", revenue.value, quarterly_revenue_sum, tolerance_pct=5.0)
        )

    missing_required = sum(1 for d in (revenue, equity_book_value) if d.is_missing)
    confidence = confidence_score(reconciliations, missing_required)

    return CompanyDataset(
        ticker=stock.ticker,
        company_name=info.get("longName") or info.get("shortName") or stock.ticker,
        price_currency=price_ccy,
        financial_currency=fin_ccy,
        fx=fx,
        basis="consolidated",  # yfinance returns consolidated by default for Indian names
        sector=info.get("sector"),
        industry=info.get("industry"),
        price=price,
        market_cap=market_cap,
        shares=shares,
        revenue=revenue,
        ebitda=ebitda,
        ebit=ebit,
        pat=pat,
        depreciation_amortisation=d_a,
        capex=capex,
        fcf=fcf,
        borrowings_ex_leases=borrowings_ex_leases,
        lease_liabilities=lease_liabilities,
        cash=cash,
        current_investments=current_investments,
        equity_book_value=equity_book_value,
        trailing_eps=trailing_eps,
        book_value_per_share=book_value_per_share,
        dividend_per_share=dividend_per_share,
        return_on_equity=return_on_equity,
        reconciliations=reconciliations,
        confidence=confidence,
    )


def net_debt_of(ds: CompanyDataset):
    """Convenience: compute net debt from a dataset's borrowings/cash datums,
    treating missing components as 0 *only* when at least borrowings is present
    (a name with no debt line genuinely has no borrowings)."""
    if ds.borrowings_ex_leases.is_missing:
        return None
    return compute_net_debt(
        borrowings_ex_leases=ds.borrowings_ex_leases.value,
        lease_liabilities=0.0 if ds.lease_liabilities.is_missing else ds.lease_liabilities.value,
        cash_and_equivalents=0.0 if ds.cash.is_missing else ds.cash.value,
        current_investments=0.0 if ds.current_investments.is_missing else ds.current_investments.value,
    )
