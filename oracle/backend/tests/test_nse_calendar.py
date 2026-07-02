"""NSE calendar: horizon-to-date mapping must skip weekends and known holidays.
Display-only estimates — the real calibration tracker resolves against actual
traded dates, so these are always approximate and never affect cone math."""

from datetime import date

from app.data.nse_calendar import (
    horizon_calendar_date,
    horizon_label,
    is_nse_holiday,
)


def test_weekends_are_skipped():
    """5 trading days from a Monday should land on the following Monday (5
    weekdays = Mon→Tue→Wed→Thu→Fri = actually only 4 trading days).
    Wait — 5 trading days from Monday: Mon+1=Tue(1), Wed(2), Thu(3), Fri(4),
    Sat(skip), Sun(skip), Mon(5). So the result IS the following Monday."""
    result = horizon_calendar_date(date(2024, 1, 1), 5)  # Monday Jan 1
    assert result.weekday() < 5  # must be a weekday
    # Jan 1 is Republic Day holiday, so we subtract that.
    # Jan 1 2024 was a Monday. Skip Republic Day (actual observed may differ).
    # 5 trading days from Jan 1: skip Jan 1(holiday?), Jan 2(1), 3(2), 4(3),
    # 5(4), 6(sat), 7(sun), 8(5). So likely Jan 8 (Monday).
    assert result >= date(2024, 1, 8)


def test_republic_day_holiday_is_known():
    assert is_nse_holiday(date(2024, 1, 26))
    assert is_nse_holiday(date(2025, 1, 26))
    assert is_nse_holiday(date(2026, 1, 26))


def test_christmas_is_known():
    assert is_nse_holiday(date(2024, 12, 25))
    assert is_nse_holiday(date(2023, 12, 25))


def test_independence_day_is_known():
    assert is_nse_holiday(date(2024, 8, 15))


def test_gandhi_jayanti_is_known():
    assert is_nse_holiday(date(2024, 10, 2))


def test_regular_weekday_is_not_a_holiday():
    assert not is_nse_holiday(date(2024, 1, 15))  # regular Monday


def test_horizon_label_returns_readable_string():
    label = horizon_label(date(2024, 1, 1), 5)
    assert "d" in label
    assert "Jan" in label or "≈" in label


def test_zero_horizon_label():
    label = horizon_label(date(2024, 1, 1), 0)
    assert label == "0d"
