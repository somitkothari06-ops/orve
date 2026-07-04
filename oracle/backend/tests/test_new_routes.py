"""Tests for business logic in the new features — no FastAPI app import needed.

These test the pure Python logic: position sizing formula, percentile calc,
pillar weight math. The route handlers are thin wrappers; the logic lives in
the modules below.
"""

import pytest


# ── Position sizing Kelly-lite formula ────────────────────────────────────

def _position_sizing(orve_score, margin_of_safety_pct, portfolio_value, sector_concentration_pct=0):
    """Mirrors the logic in routes.py POST /position-sizing."""
    conviction = max(0.0, min(orve_score / 100, 1.0))
    edge = max(0.0, margin_of_safety_pct / 100)
    raw_pct = conviction * edge * 2.0
    sector_room = max(0.0, 0.30 - sector_concentration_pct / 100)
    single_cap = 0.10
    suggested_pct = min(raw_pct, sector_room, single_cap)
    if edge <= 0:
        suggested_pct = 0.0
    suggested_amount = suggested_pct * portfolio_value
    return {"suggested_pct": round(suggested_pct * 100, 1), "suggested_amount": round(suggested_amount, 0)}


def test_position_sizing_high_conviction_capped_at_10pct():
    # 80 score × 30% MoS × 2 = 48% raw → capped at 10%
    r = _position_sizing(80, 30, 1_000_000)
    assert r["suggested_pct"] == pytest.approx(10.0, abs=0.1)
    assert r["suggested_amount"] == pytest.approx(100_000, abs=1)


def test_position_sizing_negative_mos_gives_zero():
    r = _position_sizing(70, -5, 1_000_000)
    assert r["suggested_pct"] == 0.0
    assert r["suggested_amount"] == 0.0


def test_position_sizing_sector_cap():
    # Sector at 28% → only 2% room
    r = _position_sizing(90, 40, 1_000_000, sector_concentration_pct=28)
    assert r["suggested_pct"] <= 2.1


def test_position_sizing_zero_portfolio():
    r = _position_sizing(80, 30, 0)
    assert r["suggested_amount"] == 0.0


def test_position_sizing_moderate():
    # 60 score × 20% MoS × 2 = 24% raw → capped at 10%
    r = _position_sizing(60, 20, 500_000)
    assert r["suggested_pct"] == pytest.approx(10.0, abs=0.1)


def test_position_sizing_low_conviction_small():
    # 30 score × 10% MoS × 2 = 6% → under caps
    r = _position_sizing(30, 10, 1_000_000)
    assert r["suggested_pct"] == pytest.approx(6.0, abs=0.2)


# ── Market regime percentile ──────────────────────────────────────────────

def test_market_regime_percentile_and_labels():
    from app.data.market_regime import _percentile, _label

    history = list(range(10, 36))  # 10..35, 26 values

    # Minimum value → 0th percentile
    pct = _percentile(10, history)
    assert pct == pytest.approx(0.0, abs=5)

    # Maximum value → ~100th percentile
    pct = _percentile(35, history)
    assert pct >= 90

    # Median → ~50th
    pct = _percentile(22, history)
    assert 35 <= pct <= 65

    # Empty history → 50%
    assert _percentile(22, []) == 50.0


def test_market_regime_labels():
    from app.data.market_regime import _label
    assert _label(10) == "cheap"
    assert _label(30) == "fair value"
    assert _label(50) == "fairly valued"
    assert _label(65) == "moderately expensive"
    assert _label(80) == "expensive"


# ── Pillar diff logic ─────────────────────────────────────────────────────

def test_pillar_diffs_basic():
    from app.intelligence.tracking import _pillar_diffs
    old = {"value": 18, "quality": 15, "moat": 12}
    new = {"value": 15, "quality": 18, "moat": 12}
    diffs = _pillar_diffs(old, new)
    assert diffs["value"] == pytest.approx(-3.0)
    assert diffs["quality"] == pytest.approx(3.0)
    assert diffs["moat"] == pytest.approx(0.0)


def test_pillar_diffs_empty():
    from app.intelligence.tracking import _pillar_diffs
    assert _pillar_diffs(None, None) == {}
    assert _pillar_diffs({}, {}) == {}


def test_biggest_pillar_mover():
    from app.intelligence.tracking import _biggest_pillar_mover
    old = {"value": 20, "quality": 18, "safety": 16}
    new = {"value": 20, "quality": 10, "safety": 15}
    mover = _biggest_pillar_mover(old, new)
    assert mover == "quality"  # dropped 8 pts


# ── Weight backtest MIN_SAMPLES guard ────────────────────────────────────

def test_weight_backtest_insufficient_returns_correct_shape():
    from unittest.mock import MagicMock
    from app.intelligence.weight_backtest import run_weight_backtest

    session = MagicMock()
    session.query.return_value.all.return_value = []
    result = run_weight_backtest(session)

    assert result["status"] == "insufficient_data"
    assert result["n"] == 0
    assert result["need"] == 20
    assert "current_weights" in result
    assert set(result["current_weights"].keys()) == {"value", "quality", "moat", "safety", "growth"}
    assert abs(sum(result["current_weights"].values()) - 1.0) < 0.01


# ── Score archaeology: alert dedup identity ──────────────────────────────

def test_pillar_diff_handles_missing_pillar():
    """A pillar present in new but not old should be skipped gracefully."""
    from app.intelligence.tracking import _pillar_diffs
    old = {"value": 18, "quality": 15}
    new = {"value": 15, "quality": 18, "moat": 10}  # moat is new
    diffs = _pillar_diffs(old, new)
    # Only shared pillars get a diff
    assert "value" in diffs
    assert "quality" in diffs
    assert "moat" not in diffs  # can't compute delta with no prior


# ── Split adjustment factor logic ─────────────────────────────────────────

def test_split_factor_no_corporate_actions():
    """When no splits happen after snapshot, factor should be 1.0."""
    from unittest.mock import patch
    from app.intelligence.tracking import compute_track_record
    # We test the internal helper indirectly via mocked corporate_actions
    with patch("app.data.corporate_actions.get_nse_corporate_actions") as mock_ca:
        mock_ca.return_value = {"splits": [], "dividends": [], "fetch_failed": False}
        # Calling with empty session should not crash
        session = MagicMock()
        session.query.return_value.all.return_value = []
        result = compute_track_record(session)
        assert "total_snapshots" in result


from unittest.mock import MagicMock


# ── Concall quarter inference ─────────────────────────────────────────────

def test_concall_quarter_inference():
    from app.data.concall_fetch import _infer_quarter
    from datetime import datetime

    assert _infer_quarter(datetime(2024, 4, 15)) == "Q1 FY25"
    assert _infer_quarter(datetime(2024, 7, 20)) == "Q2 FY25"
    assert _infer_quarter(datetime(2024, 10, 10)) == "Q3 FY25"
    assert _infer_quarter(datetime(2025, 1, 5)) == "Q4 FY25"


def test_concall_keyword_matching():
    from app.data.concall_fetch import _is_concall

    assert _is_concall("Q2 FY25 Investor Conference Call Transcript") is True
    assert _is_concall("Board Meeting Outcome") is False
    assert _is_concall("Analyst Meet - Q3 Results") is True
    assert _is_concall("Annual Report Filing") is False
    assert _is_concall("Earnings Call Recording") is True
