"""Glue: turn raw StockData into DCFAssumptions and a MultiplesSnapshot.

Isolated here so the FX-currency reconciliation (financial statements can
be reported in a different currency than the price, e.g. USD financials
for an INR-priced `.NS` listing) is applied in exactly one place.
"""

from app.data.fetch import StockData, fx_rate_to_price_currency, latest_price
from app.valuation.dcf import DCFAssumptions
from app.valuation.multiples import MultiplesSnapshot, compute_multiples


def build_dcf_assumptions(
    stock: StockData,
    initial_growth_rate: float = 0.10,
    terminal_growth_rate: float = 0.04,
    wacc: float = 0.11,
    projection_years: int = 5,
) -> DCFAssumptions:
    fx = fx_rate_to_price_currency(stock)

    fcf_series = stock.cashflow.loc["Free Cash Flow"].dropna()
    if fcf_series.empty:
        raise ValueError(f"No Free Cash Flow data available for {stock.ticker!r}")
    fcf0 = float(fcf_series.iloc[0]) * fx

    shares_outstanding = stock.info.get("sharesOutstanding")
    if not shares_outstanding:
        # Derive from market cap ÷ current price as fallback
        market_cap = stock.info.get("marketCap")
        price = latest_price(stock)
        if market_cap and price:
            shares_outstanding = market_cap / price / fx
        else:
            raise ValueError(f"No shares outstanding figure available for {stock.ticker!r}")

    total_debt = (stock.info.get("totalDebt") or 0) * fx
    total_cash = (stock.info.get("totalCash") or 0) * fx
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
