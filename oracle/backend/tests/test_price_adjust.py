"""Golden tests for the split/bonus price-adjustment layer (Spec 3 Phase 2.5).

The pipeline's immune system: for known corporate actions, the ADJUSTED series
must be continuous (no fake >30% single-day move at the ex-date) and pre-action
prices must line up with post-action levels. Also verifies that dividends,
rights and buybacks do NOT move the price (matching yfinance auto_adjust), and
that split+bonus on the same ex-date compound.

All synthetic + in-memory — no network, no real DB.
"""

import sqlite3
from datetime import date, timedelta

import pandas as pd

from app.data import store
from app.data.adjust import action_factor, adjusted_history


def _conn():
    c = sqlite3.connect(":memory:")
    store.ensure_schema(c)
    return c


def _seed_prices(conn, isin, pre_level, post_level, ex_date, n=10):
    """n flat days at pre_level up to (but not including) ex_date, then n flat
    days at post_level from ex_date onward. Simulates a clean split."""
    ex = date.fromisoformat(ex_date)
    rows = []
    for i in range(n, 0, -1):
        d = (ex - timedelta(days=i)).isoformat()
        rows.append((isin, d, isin, "EQ", pre_level, pre_level, pre_level, pre_level, pre_level, 1000, 0, None, None, "NSE", "now"))
    for i in range(0, n):
        d = (ex + timedelta(days=i)).isoformat()
        rows.append((isin, d, isin, "EQ", post_level, post_level, post_level, post_level, post_level, 2000, 0, None, None, "NSE", "now"))
    conn.executemany(
        "INSERT OR REPLACE INTO eod_prices VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()


def _add_action(conn, isin, ex_date, atype, num, den):
    conn.execute(
        "INSERT OR REPLACE INTO corporate_actions "
        "(isin, ex_date, action_type, ratio_num, ratio_den, amount, raw_text, source) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (isin, ex_date, atype, num, den, None, f"{atype} {num}:{den}", "TEST"))
    conn.commit()


def _max_daily_move(df):
    return df["Close"].pct_change().abs().max()


# ── factor math ───────────────────────────────────────────────────────────────

def test_action_factor_split_and_bonus():
    assert action_factor("SPLIT", 2, 1) == 2.0            # 2:1 split
    assert action_factor("SPLIT", 10, 2) == 5.0           # face RS10 -> RS2
    assert action_factor("BONUS", 1, 1) == 2.0            # 1 free per 1 held
    assert action_factor("BONUS", 1, 2) == 1.5            # 1 free per 2 held
    assert action_factor("DIVIDEND", 5, 1) == 1.0         # non-adjusting
    assert action_factor("RIGHTS", 1, 4) == 1.0           # not auto-adjusted
    assert action_factor("SPLIT", 0, 1) == 1.0            # unusable ratio -> no-op


# ── golden: continuity across a 2:1 split ─────────────────────────────────────

def test_split_2to1_series_is_continuous():
    conn = _conn()
    _seed_prices(conn, "INE0000001", pre_level=1000.0, post_level=500.0, ex_date="2025-03-10")
    _add_action(conn, "INE0000001", "2025-03-10", "SPLIT", 2, 1)
    df = adjusted_history(conn, "INE0000001")
    # raw would jump -50% at the ex-date; adjusted must be flat.
    assert _max_daily_move(df) < 0.30
    # pre-split adjusted level lines up with the post-split level.
    assert abs(df["Close"].iloc[0] - 500.0) < 1.0
    assert abs(df["Close"].iloc[-1] - 500.0) < 1.0


def test_bonus_1to1_series_is_continuous():
    conn = _conn()
    _seed_prices(conn, "INE0000002", pre_level=800.0, post_level=400.0, ex_date="2025-06-02")
    _add_action(conn, "INE0000002", "2025-06-02", "BONUS", 1, 1)
    df = adjusted_history(conn, "INE0000002")
    assert _max_daily_move(df) < 0.30
    assert abs(df["Close"].iloc[0] - 400.0) < 1.0


def test_face_value_split_10to2_series_is_continuous():
    conn = _conn()
    _seed_prices(conn, "INE0000003", pre_level=1000.0, post_level=200.0, ex_date="2024-11-01")
    _add_action(conn, "INE0000003", "2024-11-01", "SPLIT", 10, 2)  # factor 5
    df = adjusted_history(conn, "INE0000003")
    assert _max_daily_move(df) < 0.30
    assert abs(df["Close"].iloc[0] - 200.0) < 1.0


# ── same-day split + bonus compound ───────────────────────────────────────────

def test_same_day_split_and_bonus_compound():
    conn = _conn()
    # 2:1 split (factor 2) AND 1:1 bonus (factor 2) same day -> total factor 4.
    _seed_prices(conn, "INE0000004", pre_level=2000.0, post_level=500.0, ex_date="2025-01-15")
    _add_action(conn, "INE0000004", "2025-01-15", "SPLIT", 2, 1)
    _add_action(conn, "INE0000004", "2025-01-15", "BONUS", 1, 1)
    df = adjusted_history(conn, "INE0000004")
    assert _max_daily_move(df) < 0.30
    assert abs(df["Close"].iloc[0] - 500.0) < 1.0  # 2000/4 == 500


# ── non-adjusting actions leave the raw jump intact ───────────────────────────

def test_rights_and_dividends_do_not_adjust():
    conn = _conn()
    _seed_prices(conn, "INE0000005", pre_level=1000.0, post_level=900.0, ex_date="2025-02-20")
    _add_action(conn, "INE0000005", "2025-02-20", "RIGHTS", 1, 4)
    _add_action(conn, "INE0000005", "2025-02-20", "DIVIDEND", 10, 1)
    df = adjusted_history(conn, "INE0000005")
    # no split/bonus -> series untouched, the real -10% move stays.
    assert abs(df["Close"].iloc[0] - 1000.0) < 0.01
    assert abs(df["Close"].iloc[-1] - 900.0) < 0.01


def test_volume_scales_up_by_factor():
    conn = _conn()
    _seed_prices(conn, "INE0000006", pre_level=1000.0, post_level=500.0, ex_date="2025-03-10")
    _add_action(conn, "INE0000006", "2025-03-10", "SPLIT", 2, 1)
    df = adjusted_history(conn, "INE0000006")
    # pre-split raw volume 1000 -> adjusted 2000 (×factor), matching yfinance.
    assert abs(df["Volume"].iloc[0] - 2000.0) < 0.01


def test_no_rows_returns_empty_frame():
    conn = _conn()
    df = adjusted_history(conn, "INE_UNKNOWN")
    assert isinstance(df, pd.DataFrame) and df.empty


def test_store_wrapper_delegates():
    conn = _conn()
    _seed_prices(conn, "INE0000007", pre_level=1000.0, post_level=500.0, ex_date="2025-03-10")
    _add_action(conn, "INE0000007", "2025-03-10", "SPLIT", 2, 1)
    df = store.adjusted_history("INE0000007", conn=conn)
    assert _max_daily_move(df) < 0.30


def test_same_event_from_two_sources_not_double_counted():
    """Yahoo records a 1:1 bonus as SPLIT 2.0; NSE records it as BONUS 1:1.
    Both on the same ex-date must count ONCE (factor 2), not compound to 4."""
    conn = _conn()
    _seed_prices(conn, "INE0000008", pre_level=1000.0, post_level=500.0, ex_date="2025-03-10")
    conn.execute("INSERT OR REPLACE INTO corporate_actions VALUES "
                 "('INE0000008','2025-03-10','BONUS',1,1,NULL,'Bonus 1:1','NSE')")
    conn.execute("INSERT OR REPLACE INTO corporate_actions VALUES "
                 "('INE0000008','2025-03-10','SPLIT',2,1,NULL,'yfinance split 2.0','YFINANCE')")
    conn.commit()
    df = adjusted_history(conn, "INE0000008")
    assert _max_daily_move(df) < 0.30
    assert abs(df["Close"].iloc[0] - 500.0) < 1.0  # 1000/2, NOT 1000/4


def test_yfinance_only_action_still_used():
    conn = _conn()
    _seed_prices(conn, "INE0000009", pre_level=1000.0, post_level=500.0, ex_date="2025-03-10")
    conn.execute("INSERT OR REPLACE INTO corporate_actions VALUES "
                 "('INE0000009','2025-03-10','SPLIT',2,1,NULL,'yfinance split 2.0','YFINANCE')")
    conn.commit()
    df = adjusted_history(conn, "INE0000009")
    assert abs(df["Close"].iloc[0] - 500.0) < 1.0  # Yahoo-only date still adjusts
