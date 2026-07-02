"""Ingestion-adapter tests (§4). Uses a synthetic StockData — no network."""

from dataclasses import dataclass

import pandas as pd

from app.data.dataset import ingest_from_yfinance, net_debt_of


@dataclass
class FakeStock:
    ticker: str
    info: dict
    price_history: pd.DataFrame
    financials: pd.DataFrame
    balance_sheet: pd.DataFrame
    cashflow: pd.DataFrame
    quarterly_financials: pd.DataFrame = None

    def __post_init__(self):
        if self.quarterly_financials is None:
            self.quarterly_financials = pd.DataFrame()


def _frame(rows: dict, col="2024-03-31") -> pd.DataFrame:
    return pd.DataFrame({pd.Timestamp(col): rows}).rename_axis(index=None)


def _profitable_stock(currency="INR", financial_currency="INR"):
    prices = pd.DataFrame(
        {"Close": [1000.0, 1041.2]},
        index=pd.to_datetime(["2026-06-24", "2026-06-25"]),
    )
    info = {
        "currency": currency,
        "financialCurrency": financial_currency,
        "longName": "Test Co",
        "marketCap": 1041.2 * 4_000_000_000,
        "sharesOutstanding": 4_000_000_000,
        "trailingEps": 76.0,
        "bookValue": 228.0,
        "returnOnEquity": 0.30,
        "ebitda": 4_000_000_000,
        "totalCash": 3_000_000_000,
    }
    financials = _frame({
        "Total Revenue": 1_500_000_000_000,
        "EBITDA": 4_000_000_000,
        "EBIT": 3_500_000_000,
        "Net Income": 2_600_000_000,
        "Diluted Average Shares": 4_050_000_000,
        "Basic Average Shares": 4_000_000_000,
    })
    balance = _frame({
        "Total Debt": 1_000_000_000,
        "Capital Lease Obligations": 200_000_000,
        "Cash And Cash Equivalents": 3_000_000_000,
        "Common Stock Equity": 900_000_000_000,
    })
    cashflow = _frame({
        "Free Cash Flow": 2_200_000_000,
        "Capital Expenditure": -300_000_000,
        "Depreciation And Amortization": 400_000_000,
    })
    return FakeStock("TEST.NS", info, prices, financials, balance, cashflow)


def test_no_fx_when_currencies_match():
    ds = ingest_from_yfinance(_profitable_stock(), fx_rate=1.0)
    assert ds.revenue.value == 1_500_000_000_000
    assert not ds.is_loss_maker
    assert ds.sector is None or isinstance(ds.sector, str)


def test_fx_converts_statement_figures_only():
    # financials in USD, price in INR, rate 83
    ds = ingest_from_yfinance(_profitable_stock(currency="INR", financial_currency="USD"), fx_rate=83.0)
    # statement figure scaled by FX...
    assert ds.revenue.value == 1_500_000_000_000 * 83.0
    # ...but per-share market figure (EPS) is NOT scaled (already price ccy)
    assert ds.trailing_eps.value == 76.0


def test_net_debt_uses_fixed_formula():
    ds = ingest_from_yfinance(_profitable_stock(), fx_rate=1.0)
    nd = net_debt_of(ds)
    # borrowings_ex_leases = 1,000,000,000 - 200,000,000 = 800,000,000
    # cash = 3,000,000,000 ; current_investments missing -> 0
    # net = 800,000,000 - 3,000,000,000 = -2,200,000,000 (net cash)
    assert nd.without_leases == -2_200_000_000
    assert nd.with_leases == -2_000_000_000  # + lease 200m


def test_loss_maker_detected_from_negative_pat():
    stock = _profitable_stock()
    stock.financials.loc["Net Income"] = -5_000_000_000
    stock.cashflow.loc["Free Cash Flow"] = -1_000_000_000
    ds = ingest_from_yfinance(stock, fx_rate=1.0)
    assert ds.is_loss_maker
    assert ds.pat.value == -5_000_000_000


def test_missing_field_is_missing_not_zero():
    stock = _profitable_stock()
    stock.balance_sheet = stock.balance_sheet.drop(index="Common Stock Equity")
    ds = ingest_from_yfinance(stock, fx_rate=1.0)
    assert ds.equity_book_value.is_missing
    assert ds.equity_book_value.value is None


def _quarterly_frame(values: list[float]) -> pd.DataFrame:
    """Builds a quarterly_financials-shaped frame: columns are quarter-end
    dates, most recent first, like the real yfinance shape."""
    cols = [pd.Timestamp("2024-03-31"), pd.Timestamp("2023-12-31"), pd.Timestamp("2023-09-30"), pd.Timestamp("2023-06-30")][: len(values)]
    return pd.DataFrame({col: {"Total Revenue": v} for col, v in zip(cols, values)})


def test_ttm_vs_four_quarters_ties_when_consistent():
    stock = _profitable_stock()
    # four quarters summing to exactly the annual revenue (1,500,000,000,000)
    stock.quarterly_financials = _quarterly_frame([400_000_000_000, 380_000_000_000, 370_000_000_000, 350_000_000_000])
    ds = ingest_from_yfinance(stock, fx_rate=1.0)
    check = next((r for r in ds.reconciliations if r.name == "TTM revenue vs trailing 4 quarters"), None)
    assert check is not None
    assert check.passed


def test_ttm_vs_four_quarters_catches_a_real_mismatch():
    stock = _profitable_stock()
    # four quarters summing to barely half the annual figure -> should fail
    stock.quarterly_financials = _quarterly_frame([200_000_000_000, 180_000_000_000, 170_000_000_000, 150_000_000_000])
    ds = ingest_from_yfinance(stock, fx_rate=1.0)
    check = next(r for r in ds.reconciliations if r.name == "TTM revenue vs trailing 4 quarters")
    assert not check.passed
    assert ds.confidence < 100.0


def test_ttm_check_absent_when_quarterly_data_unavailable():
    stock = _profitable_stock()  # quarterly_financials defaults to empty
    ds = ingest_from_yfinance(stock, fx_rate=1.0)
    names = [r.name for r in ds.reconciliations]
    assert "TTM revenue vs trailing 4 quarters" not in names


def test_provenance_present_on_every_figure():
    ds = ingest_from_yfinance(_profitable_stock(), fx_rate=1.0).to_dict()
    for name, fig in ds["figures"].items():
        assert "provenance" in fig
        assert fig["provenance"]["source"]
        assert fig["provenance"]["as_of"]
