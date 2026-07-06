"""Persist a canonical CompanyDataset into typed SQLite columns (§4)."""

from __future__ import annotations

from datetime import datetime, timezone

from app.data.dataset import CompanyDataset
from app.db.models import CompanyFinancials


def _val(datum) -> float | None:
    return None if datum.is_missing else datum.value


def to_company_financials(ds: CompanyDataset) -> CompanyFinancials:
    """Map a dataset to a typed ORM row. Missing figures stay NULL (never 0)."""
    return CompanyFinancials(
        ticker=ds.ticker,
        fetched_at=datetime.now(timezone.utc),
        basis=ds.basis,
        price_currency=ds.price_currency,
        financial_currency=ds.financial_currency,
        fx_rate=ds.fx.rate,
        fx_as_of=ds.fx.as_of.isoformat(),
        price=_val(ds.price),
        market_cap=_val(ds.market_cap),
        revenue=_val(ds.revenue),
        ebitda=_val(ds.ebitda),
        ebit=_val(ds.ebit),
        pat=_val(ds.pat),
        depreciation_amortisation=_val(ds.depreciation_amortisation),
        capex=_val(ds.capex),
        fcf=_val(ds.fcf),
        borrowings_ex_leases=_val(ds.borrowings_ex_leases),
        lease_liabilities=_val(ds.lease_liabilities),
        cash=_val(ds.cash),
        current_investments=_val(ds.current_investments),
        equity_book_value=_val(ds.equity_book_value),
        trailing_eps=_val(ds.trailing_eps),
        book_value_per_share=_val(ds.book_value_per_share),
        dividend_per_share=_val(ds.dividend_per_share),
        return_on_equity=_val(ds.return_on_equity),
        diluted_weighted_shares=ds.shares.diluted_weighted,
        basic_shares=ds.shares.basic,
        sector=ds.sector,
        industry=ds.industry,
        is_loss_maker=1 if ds.is_loss_maker else 0,
        provenance={name: fig["provenance"] for name, fig in ds.to_dict()["figures"].items()},
        reconciliations=[r.to_dict() for r in ds.reconciliations],
        confidence=ds.confidence,
    )
