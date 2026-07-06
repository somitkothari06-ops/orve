"""Ticker autocomplete tests — best-effort, never raises, Indian listings
preferenced. The data-store search is mocked so this runs offline.

After the Spec-3 Phase-1 migration, ticker_search reaches yfinance only through
app.data.store, so the tests patch `app.data.ticker_search.store.search_quotes`
(which returns the raw quotes list directly) instead of yfinance's Search.
"""

from unittest.mock import patch

from app.data.ticker_search import search_tickers


def test_short_query_returns_nothing_without_network_call():
    with patch("app.data.ticker_search.store.search_quotes") as mock_search:
        assert search_tickers("a") == []
        mock_search.assert_not_called()


def test_maps_yfinance_quotes_to_clean_shape():
    rows = [{"symbol": "TATACAP.NS", "shortname": "TATA CAPITAL LIMITED", "exchange": "NSI", "quoteType": "EQUITY"}]
    with patch("app.data.ticker_search.store.search_quotes", return_value=rows):
        results = search_tickers("tata capital")
    assert results == [{"symbol": "TATACAP.NS", "name": "TATA CAPITAL LIMITED", "exchange": "NSI", "type": "EQUITY"}]


def test_skips_quotes_missing_symbol_or_name():
    rows = [
        {"symbol": "TATACAP.NS", "shortname": "TATA CAPITAL LIMITED", "exchange": "NSI", "quoteType": "EQUITY"},
        {"symbol": None, "shortname": "Garbage", "exchange": "NSI", "quoteType": "EQUITY"},
        {"symbol": "XYZ", "shortname": None, "longname": None, "exchange": "NSI", "quoteType": "EQUITY"},
    ]
    with patch("app.data.ticker_search.store.search_quotes", return_value=rows):
        results = search_tickers("tata")
    assert len(results) == 1
    assert results[0]["symbol"] == "TATACAP.NS"


def test_indian_listings_sorted_first():
    rows = [
        {"symbol": "INFY", "shortname": "Infosys ADR", "exchange": "NMS", "quoteType": "EQUITY"},
        {"symbol": "INFY.NS", "shortname": "INFOSYS LIMITED", "exchange": "NSI", "quoteType": "EQUITY"},
        {"symbol": "IOY.F", "shortname": "Infosys Frankfurt", "exchange": "FRA", "quoteType": "EQUITY"},
    ]
    with patch("app.data.ticker_search.store.search_quotes", return_value=rows):
        results = search_tickers("infosys")
    assert results[0]["symbol"] == "INFY.NS"


def test_network_failure_returns_empty_not_raises():
    with patch("app.data.ticker_search.store.search_quotes", side_effect=Exception("boom")):
        assert search_tickers("infosys") == []


def test_falls_back_to_longname_when_shortname_missing():
    rows = [{"symbol": "TCS.NS", "shortname": None, "longname": "Tata Consultancy Services", "exchange": "NSI", "quoteType": "EQUITY"}]
    with patch("app.data.ticker_search.store.search_quotes", return_value=rows):
        results = search_tickers("tcs")
    assert results[0]["name"] == "Tata Consultancy Services"


def test_filters_out_futures_currencies_and_indices():
    """The real bug: a name query like "tata" can match a futures contract
    or other non-equity instrument in the vendor's generic search — surfacing
    that to a user looking for a company to research is just noise/confusion."""
    rows = [
        {"symbol": "TATACAP.NS", "shortname": "TATA CAPITAL LIMITED", "exchange": "NSI", "quoteType": "EQUITY"},
        {"symbol": "HET=F", "shortname": "Lean Hogs TAS Futures,Oct-2026", "exchange": "CME", "quoteType": "FUTURE"},
        {"symbol": "INR=X", "shortname": "USD/INR", "exchange": "CCY", "quoteType": "CURRENCY"},
        {"symbol": "^NSEI", "shortname": "NIFTY 50", "exchange": "NSI", "quoteType": "INDEX"},
        {"symbol": "BTC-USD", "shortname": "Bitcoin USD", "exchange": "CCC", "quoteType": "CRYPTOCURRENCY"},
    ]
    with patch("app.data.ticker_search.store.search_quotes", return_value=rows):
        results = search_tickers("tata")
    assert len(results) == 1
    assert results[0]["symbol"] == "TATACAP.NS"


def test_requests_more_raw_results_than_it_returns_to_offset_filtering():
    # Empty results trigger the bare-ticker .NS probe fallback — patch it too so
    # the test stays fully offline.
    with patch("app.data.ticker_search.store.search_quotes", return_value=[]) as mock_search, \
         patch("app.data.ticker_search.store.probe_info", return_value={}):
        search_tickers("tata", max_results=8)
    assert mock_search.call_args.kwargs.get("max_results") == 32 or mock_search.call_args.args[1] == 32
