"""Tests for the You-vs-the-model scorecard. Pure-function coverage over the
override-detection and hindsight-grading logic."""

from app.intelligence.scorecard import compute_scorecard, _is_override, _is_aligned


def _d(ticker, action, verdict, p0, qty=None, name=None):
    return {"ticker": ticker, "company_name": name or ticker, "action": action,
            "verdict": verdict, "price_at_decision": p0, "quantity": qty}


def test_override_detection():
    assert _is_override("BUY", "AVOID") == "bullish"
    assert _is_override("SELL", "BUY") == "bearish"
    assert _is_override("BUY", "BUY") is None       # agreement
    assert _is_override("WATCH", "AVOID") is None    # ambiguous
    assert _is_override("SELL", "AVOID") is None      # agreement (both bearish)


def test_alignment_detection():
    assert _is_aligned("BUY", "BUY")
    assert _is_aligned("SELL", "AVOID")
    assert not _is_aligned("BUY", "AVOID")


def test_bullish_override_that_paid_off():
    # Bought what the model said AVOID at 100; now 130 -> user right, +₹3000 on 100 shares
    decisions = [_d("X.NS", "BUY", "AVOID", 100, qty=100)]
    sc = compute_scorecard(decisions, {"X.NS": 130})
    assert sc.overrides == 1 and sc.overrides_user_right == 1
    assert sc.overrides_model_right == 0
    assert sc.net_override_rupees == 3000.0
    assert sc.win_rate_pct == 100
    assert "right 1" in sc.headline


def test_bullish_override_that_flopped():
    # Bought an AVOID at 100; now 70 -> model was right, -₹3000
    sc = compute_scorecard([_d("X.NS", "BUY", "AVOID", 100, qty=100)], {"X.NS": 70})
    assert sc.overrides_user_right == 0 and sc.overrides_model_right == 1
    assert sc.net_override_rupees == -3000.0
    assert "cost about" in sc.detail


def test_bearish_override_that_paid_off():
    # Sold what the model said BUY at 100; now 80 -> user avoided a loss, right, +₹2000
    sc = compute_scorecard([_d("Y.NS", "SELL", "BUY", 100, qty=100)], {"Y.NS": 80})
    assert sc.overrides == 1 and sc.overrides_user_right == 1
    assert sc.net_override_rupees == 2000.0


def test_bearish_override_that_flopped():
    # Sold a model BUY at 100; now 120 -> model was right, user left ₹2000 on the table
    sc = compute_scorecard([_d("Y.NS", "SELL", "BUY", 100, qty=100)], {"Y.NS": 120})
    assert sc.overrides_model_right == 1
    assert sc.net_override_rupees == -2000.0


def test_aligned_decisions_are_not_overrides():
    decisions = [_d("A.NS", "BUY", "BUY", 100, qty=10), _d("B.NS", "SELL", "AVOID", 50, qty=5)]
    sc = compute_scorecard(decisions, {"A.NS": 150, "B.NS": 40})
    assert sc.overrides == 0 and sc.aligned == 2
    assert "moved with the model" in sc.headline


def test_missing_price_is_unresolved():
    # No current price -> can't grade, not counted as an override outcome
    sc = compute_scorecard([_d("Z.NS", "BUY", "AVOID", 100, qty=10)], {})
    assert sc.overrides == 0 and sc.resolved == 0
    assert "Not enough" in sc.headline or "moved with" in sc.headline


def test_zero_price_at_decision_skipped():
    sc = compute_scorecard([_d("Z.NS", "BUY", "AVOID", 0, qty=10)], {"Z.NS": 100})
    assert sc.overrides == 0


def test_override_without_quantity_grades_direction_only():
    # No quantity -> no rupee impact, but still graded right/wrong
    sc = compute_scorecard([_d("X.NS", "BUY", "AVOID", 100)], {"X.NS": 130})
    assert sc.overrides == 1 and sc.overrides_user_right == 1
    assert sc.net_override_rupees == 0.0  # nothing added without qty
    assert sc.cases[0]["rupee_impact"] is None


def test_mixed_bag_nets_correctly():
    decisions = [
        _d("A.NS", "BUY", "AVOID", 100, qty=100),   # -> 150: +5000, right
        _d("B.NS", "BUY", "AVOID", 200, qty=50),    # -> 150: -2500, wrong
        _d("C.NS", "SELL", "BUY", 100, qty=100),    # -> 90: +1000, right
        _d("D.NS", "BUY", "BUY", 100, qty=10),      # aligned, ignored
    ]
    prices = {"A.NS": 150, "B.NS": 150, "C.NS": 90, "D.NS": 120}
    sc = compute_scorecard(decisions, prices)
    assert sc.overrides == 3
    assert sc.overrides_user_right == 2 and sc.overrides_model_right == 1
    assert sc.net_override_rupees == 5000 - 2500 + 1000  # 3500
    assert sc.aligned == 1
    assert sc.win_rate_pct == 67  # 2/3


def test_empty_is_safe():
    sc = compute_scorecard([], {})
    assert sc.total_decisions == 0 and sc.overrides == 0
    assert sc.to_dict()["cases"] == []


def test_descriptive_not_advice():
    sc = compute_scorecard([_d("X.NS", "BUY", "AVOID", 100, qty=10)], {"X.NS": 130})
    text = (sc.headline + " " + sc.detail).lower()
    for banned in ("buy now", "sell now", "you should buy", "you should sell"):
        assert banned not in text
