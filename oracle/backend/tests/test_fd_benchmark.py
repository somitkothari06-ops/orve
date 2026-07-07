"""Tests for the per-stock FD-beater frame."""

from app.intelligence.fd_benchmark import fd_benchmark


def test_undervalued_stock_beats_fd():
    # fair value 30% above price over 3yr -> ~9.1% CAGR, beats a 6.5% FD
    r = fd_benchmark(current_price=100, fair_value=130, horizon_years=3, fd_rate_pct=6.5)
    assert r.available and r.beats_fd
    assert 9.0 < r.implied_cagr_pct < 9.2
    assert r.cushion_pts > 0
    assert "clears" in r.headline.lower()


def test_overvalued_stock_misses_fd():
    r = fd_benchmark(current_price=100, fair_value=90, horizon_years=3, fd_rate_pct=6.5)
    assert r.available and r.beats_fd is False
    assert r.implied_cagr_pct < 0
    assert "misses" in r.headline.lower()


def test_price_to_beat_fd_is_fd_compounded():
    r = fd_benchmark(current_price=100, fair_value=200, horizon_years=3, fd_rate_pct=7.0)
    # 100 * 1.07^3 ≈ 122.5
    assert abs(r.price_to_beat_fd - 122.5) < 0.6


def test_marginal_case_just_below_fd():
    # implied CAGR ~6% < 6.5% FD
    r = fd_benchmark(current_price=100, fair_value=119, horizon_years=3, fd_rate_pct=6.5)
    assert r.beats_fd is False and abs(r.cushion_pts) < 1.0


def test_after_tax_lower_than_pretax_for_gains():
    r = fd_benchmark(current_price=100, fair_value=150, horizon_years=3)
    assert r.after_tax_implied_cagr_pct < r.implied_cagr_pct


def test_unavailable_on_bad_inputs():
    assert fd_benchmark(0, 100, 3).available is False
    assert fd_benchmark(100, None, 3).available is False
    assert fd_benchmark(100, 120, 0).available is False


def test_conditional_language_not_a_promise():
    r = fd_benchmark(current_price=100, fair_value=140, horizon_years=3)
    text = (r.headline + " " + r.detail).lower()
    assert "if your assumptions hold" in text or "on these assumptions" in text
    for banned in ("guaranteed", "will return", "buy now", "sell now"):
        assert banned not in text
