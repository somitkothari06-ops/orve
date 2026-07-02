"""NSE trading calendar utility (§8): map trading-day horizons to actual
calendar dates so the volatility cone scales by √(trading days) using the NSE
holiday calendar, not calendar days.

The cone itself already uses trading-day counts (1, 3, 5, 10, 21) and its
calibration tracker resolves target dates against the real trading-day index
from price_history — which IS NSE-holiday-correct since those are actual traded
dates. This module adds:

  1. A known-NSE-holidays set — enough to be directionally right for near-term
     horizons (a holiday 6 months out doesn't shift a 5-trading-day cone by
     enough to matter). The exact NSE calendar is published annually; this list
     covers the major fixed-date holidays. Movable holidays (e.g. Holi, Eid)
     are approximated — logged and resolvable later by the calibration tracker's
     real-traded-date resolution.
  2. A function that, from a start date and a number of trading days forward,
     returns the calendar date (skipping weekends + NSE holidays).
  3. A display helper that maps each cone horizon to a human-readable "≈ 5
     trading days (≈ Jan 15)" label.
"""

from datetime import date, timedelta

# NSE holidays — fixed-date major holidays observed by NSE.
# Movable holidays are approximated; the exact date varies year to year.
# The calibration tracker (§8) is the safety net: it resolves target dates
# against the real trading-day index, so a wrong estimate here just means
# the display label is off by a day — never affects the actual cone math.
_KNOWN_HOLIDAYS: set[tuple[int, int]] = {
    (1, 26),   # Republic Day
    (3, 20),   # Holi (2026)
    (4, 1),    # Annual Bank Closing (2026)
    (4, 3),    # Good Friday (2026)
    (4, 14),   # Ambedkar Jayanti (2026)
    (4, 18),   # Ram Navami (2026)
    (5, 1),    # Maharashtra Day (2026)
    (8, 15),   # Independence Day
    (9, 4),    # Ganesh Chaturthi (2026)
    (10, 2),   # Gandhi Jayanti
    (10, 22),  # Dussehra (2026)
    (10, 28),  # Bakri Id / Eid-ul-Adha (2026, tentative)
    (11, 9),   # Diwali (2026)
    (11, 10),  # Diwali Balipratipada (2026)
    (11, 27),  # Guru Nanak Jayanti (2026)
    (12, 25),  # Christmas
}


def is_nse_holiday(d: date) -> bool:
    """True if d is a known NSE holiday (fixed-date or likely movable)."""
    return (d.month, d.day) in _KNOWN_HOLIDAYS


def _adjust_for_weekends_and_holidays(start: date, trading_days: int) -> date:
    """Walk forward `trading_days` trading days from `start`, skipping
    Saturdays, Sundays, and known NSE holidays.

    This is an *estimate* for display purposes only — the calibration
    tracker's real-traded-date resolution is the source of truth.
    """
    current = start
    remaining = trading_days
    while remaining > 0:
        current += timedelta(days=1)
        if current.weekday() >= 5:  # Saturday=5, Sunday=6
            continue
        if is_nse_holiday(current):
            continue
        remaining -= 1
    return current


def horizon_calendar_date(start: date, trading_days: int) -> date:
    """Given a start date and a horizon in trading days, return the
    approximate calendar date. Display-only — actual resolution uses
    the real trading-day index from price_history."""
    return _adjust_for_weekends_and_holidays(start, trading_days)


def horizon_label(start: date, trading_days: int) -> str:
    """Human-readable label like '5d (≈ Jan 15)' for display in the cone."""
    if trading_days <= 0:
        return f"{trading_days}d"
    cal_date = horizon_calendar_date(start, trading_days)
    return f"{trading_days}d (≈ {cal_date.strftime('%d %b')})"
