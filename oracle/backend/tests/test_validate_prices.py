"""Tests for the pre-flip price-validation harness (offline; both sources mocked)."""

import pandas as pd

from app.data.validate import validate, validate_ticker, _pct_diff_series


def _series(dates, closes):
    return pd.DataFrame({"Close": closes}, index=pd.DatetimeIndex([pd.Timestamp(d) for d in dates]))


def test_pct_diff_identical_is_zero():
    a = _series(["2025-01-01", "2025-01-02"], [100.0, 101.0])
    n, worst = _pct_diff_series(a, a)
    assert n == 2 and worst == 0.0


def test_pct_diff_reports_worst_gap():
    ours = _series(["2025-01-01", "2025-01-02"], [100.0, 102.0])  # 2% high on day 2
    theirs = _series(["2025-01-01", "2025-01-02"], [100.0, 100.0])
    n, worst = _pct_diff_series(ours, theirs)
    assert n == 2 and abs(worst - 2.0) < 1e-9


def test_pct_diff_aligns_only_common_dates():
    ours = _series(["2025-01-01", "2025-01-02", "2025-01-03"], [100.0, 100.0, 100.0])
    theirs = _series(["2025-01-02", "2025-01-03", "2025-01-04"], [100.0, 100.0, 100.0])
    n, worst = _pct_diff_series(ours, theirs)
    assert n == 2  # only the two overlapping dates compared


def test_validate_ticker_ok_within_tolerance():
    s = _series(["2025-01-01", "2025-01-02"], [100.0, 101.0])
    r = validate_ticker("INFY.NS", tolerance_pct=1.0, get_ours=lambda t: s, get_theirs=lambda t: s)
    assert r.ok and r.max_pct_diff == 0.0 and r.overlap_days == 2


def test_validate_ticker_fails_over_tolerance():
    ours = _series(["2025-01-01"], [105.0])
    theirs = _series(["2025-01-01"], [100.0])  # ours 5% high
    r = validate_ticker("X.NS", tolerance_pct=1.0, get_ours=lambda t: ours, get_theirs=lambda t: theirs)
    assert not r.ok and abs(r.max_pct_diff - 5.0) < 1e-9


def test_validate_flags_missing_db_data():
    r = validate_ticker("X.NS", tolerance_pct=1.0, get_ours=lambda t: None, get_theirs=lambda t: _series(["2025-01-01"], [1.0]))
    assert not r.ok and r.note == "no DB data"


def test_validate_runs_over_list():
    s = _series(["2025-01-01"], [100.0])
    results = validate(["A.NS", "B.NS"], get_ours=lambda t: s, get_theirs=lambda t: s)
    assert len(results) == 2 and all(r.ok for r in results)
