"""Tests for the crisis simulator — aligned portfolio drawdown, recovery
detection, per-holding impact, and graceful degradation."""

from app.intelligence.crisis import simulate_crisis, Crisis, CRISES


C = Crisis("t", "Test crash", "2020-01-01", "2020-12-31", "blurb")


def _series(pairs):
    return list(pairs)


def test_single_stock_drawdown_and_recovery():
    # 100 -> 50 (trough) -> 100 (recovered). One share.
    s = _series([("2020-01-01", 100), ("2020-03-01", 50), ("2020-06-01", 100)])
    r = simulate_crisis([{"ticker": "X", "shares": 1}], {"X": s}, C)
    assert r.available
    assert r.max_drawdown_pct == -50.0
    assert r.trough_date == "2020-03-01"
    assert r.recovered is True and r.recovery_date == "2020-06-01"
    assert r.start_value == 100 and r.end_value == 100


def test_not_recovered_when_end_below_start():
    s = _series([("2020-01-01", 100), ("2020-03-01", 40), ("2020-12-01", 70)])
    r = simulate_crisis([{"ticker": "X", "shares": 1}], {"X": s}, C)
    assert r.recovered is False
    assert r.net_pct == -30.0
    assert "NOT recovered" in r.detail


def test_portfolio_drawdown_is_aligned_not_summed_troughs():
    # Two stocks bottom on DIFFERENT days. Summed-trough would say -50%;
    # aligned portfolio drawdown is milder because they never bottom together.
    a = _series([("2020-01-01", 100), ("2020-03-01", 50), ("2020-05-01", 100), ("2020-07-01", 100)])
    b = _series([("2020-01-01", 100), ("2020-03-01", 100), ("2020-05-01", 50), ("2020-07-01", 100)])
    r = simulate_crisis([{"ticker": "A", "shares": 1}, {"ticker": "B", "shares": 1}],
                        {"A": a, "B": b}, C)
    # start 200; on 2020-03-01 -> 50+100=150 (-25%); on 2020-05-01 -> 100+50=150 (-25%)
    assert r.start_value == 200
    assert r.max_drawdown_pct == -25.0  # not -50


def test_forward_fill_handles_missing_dates():
    # B has no quote on 2020-03-01; its last price (100) is carried forward.
    a = _series([("2020-01-01", 100), ("2020-03-01", 50), ("2020-06-01", 100)])
    b = _series([("2020-01-01", 100), ("2020-06-01", 100)])
    r = simulate_crisis([{"ticker": "A", "shares": 1}, {"ticker": "B", "shares": 1}],
                        {"A": a, "B": b}, C)
    # 2020-03-01 -> A=50, B ffilled=100 -> 150 of 200 = -25%
    assert r.max_drawdown_pct == -25.0


def test_worst_holding_identified():
    a = _series([("2020-01-01", 100), ("2020-03-01", 80), ("2020-06-01", 100)])
    b = _series([("2020-01-01", 100), ("2020-03-01", 30), ("2020-06-01", 100)])
    r = simulate_crisis([{"ticker": "A", "shares": 1}, {"ticker": "B", "shares": 1}],
                        {"A": a, "B": b}, C)
    assert r.worst_holding == "B"


def test_excludes_holdings_without_window_data():
    a = _series([("2020-01-01", 100), ("2020-06-01", 120)])
    r = simulate_crisis([{"ticker": "A", "shares": 1}, {"ticker": "NODATA", "shares": 5}],
                        {"A": a}, C)
    assert "NODATA" in r.excluded
    assert r.available and len(r.holdings) == 1


def test_all_excluded_is_unavailable():
    r = simulate_crisis([{"ticker": "NODATA", "shares": 5}], {}, C)
    assert r.available is False
    assert "Not enough history" in r.headline


def test_zero_shares_excluded():
    a = _series([("2020-01-01", 100), ("2020-06-01", 120)])
    r = simulate_crisis([{"ticker": "A", "shares": 0}], {"A": a}, C)
    assert r.available is False


def test_shares_weight_the_portfolio():
    # Heavier weight on the stock that crashes -> deeper portfolio drawdown.
    a = _series([("2020-01-01", 100), ("2020-03-01", 50), ("2020-06-01", 100)])  # crashes
    b = _series([("2020-01-01", 100), ("2020-03-01", 100), ("2020-06-01", 100)])  # flat
    light = simulate_crisis([{"ticker": "A", "shares": 1}, {"ticker": "B", "shares": 10}], {"A": a, "B": b}, C)
    heavy = simulate_crisis([{"ticker": "A", "shares": 10}, {"ticker": "B", "shares": 1}], {"A": a, "B": b}, C)
    assert abs(heavy.max_drawdown_pct) > abs(light.max_drawdown_pct)


def test_predefined_crises_present():
    assert set(CRISES) == {"covid", "rate_hike_2022", "nbfc_2018"}
    for c in CRISES.values():
        assert c.start < c.end


def test_descriptive_not_advice():
    a = _series([("2020-01-01", 100), ("2020-03-01", 50), ("2020-06-01", 100)])
    r = simulate_crisis([{"ticker": "A", "shares": 1}], {"A": a}, C)
    text = (r.headline + " " + r.detail).lower()
    assert "forecast" in text or "historical replay" in text
    for banned in ("buy now", "sell now", "will fall", "will crash"):
        assert banned not in text
