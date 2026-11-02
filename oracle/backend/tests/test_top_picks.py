"""Tests for the Top Picks engine — pick-card construction, ranking, and the
batch orchestration with quality-gate filtering and error tolerance."""

from app.intelligence.top_picks import build_pick_card, rank_picks, run_batch


def _analysis(ticker, score, fair_value=None, price=100, verdict="BUY",
              upside=None, sector="IT", pillars=None, falsifiers=None,
              red_flags=None, delivery=None, fd=None):
    return {
        "ticker": ticker, "company_name": ticker.split(".")[0],
        "current_price": price,
        "blended": {"base": fair_value, "upside_pct_base": upside},
        "fundamentals": {"sector": sector},
        "scenario_view": {"base": {"falsifiers": falsifiers or []}},
        "intelligence": {"orve_score": score, "verdict": verdict,
                         "pillars": pillars or {}, "red_flags": red_flags or [],
                         "green_flags": []},
        "delivery_signal": delivery or {},
        "fd_benchmark": fd or {},
    }


def test_pick_card_core_fields():
    a = _analysis("INFY.NS", 82, fair_value=2000, price=1500, upside=33.3,
                  pillars={"quality": 88, "value": 70})
    card = build_pick_card(a)
    assert card["ticker"] == "INFY.NS"
    assert card["orve_score"] == 82
    assert card["fair_value"] == 2000
    # accumulation ceiling = 2000 * (1 - 0.15) = 1700
    assert card["accumulation_below"] == 1700.0
    assert card["in_accumulation_range"] is True   # 1500 <= 1700
    assert card["horizon_years"] == 3


def test_pick_card_not_in_range_when_price_above_ceiling():
    a = _analysis("X.NS", 70, fair_value=1000, price=950)  # ceiling 850
    card = build_pick_card(a)
    assert card["in_accumulation_range"] is False


def test_pick_card_none_without_score():
    a = _analysis("X.NS", None, fair_value=1000)
    assert build_pick_card(a) is None


def test_flip_triggers_include_price_and_falsifiers():
    a = _analysis("X.NS", 75, fair_value=1000, price=800,
                  falsifiers=["Revenue growth drops below 8% for two quarters."],
                  red_flags=["Receivables rising faster than sales"])
    card = build_pick_card(a)
    trigs = card["flip_triggers"]
    assert any("crossing" in t for t in trigs)          # price trigger
    assert any("Revenue growth" in t for t in trigs)    # falsifier
    assert any("Watch:" in t for t in trigs)            # red flag
    assert len(trigs) <= 4


def test_why_uses_top_pillar_and_upside():
    a = _analysis("X.NS", 80, fair_value=1000, price=700, upside=42.9,
                  pillars={"moat": 90, "value": 60})
    why = build_pick_card(a)["why"]
    assert "moat" in why.lower()
    assert "below" in why.lower()


def test_rank_orders_by_score_and_tags_rank():
    cards = [build_pick_card(_analysis(f"S{i}.NS", s, fair_value=100, price=50))
             for i, s in enumerate([60, 90, 75])]
    ranked = rank_picks(cards, top_n=10)
    assert [c["orve_score"] for c in ranked] == [90, 75, 60]
    assert [c["rank"] for c in ranked] == [1, 2, 3]


def test_rank_respects_top_n():
    cards = [build_pick_card(_analysis(f"S{i}.NS", 50 + i, fair_value=100, price=50))
             for i in range(30)]
    assert len(rank_picks(cards, top_n=5)) == 5


def test_run_batch_filters_by_quality_gate():
    from types import SimpleNamespace

    universe = ["A.NS", "B.NS", "C.NS"]
    scores = {"A.NS": 80, "B.NS": 70, "C.NS": 60}

    def analyze_fn(t):
        return _analysis(t, scores[t], fair_value=100, price=50)

    def quality_fn(t):
        # The strict gate is informational: every stock is scored and ranked,
        # with the gate result attached as a per-card badge (never exclusionary).
        return SimpleNamespace(passed=(t != "B.NS"),
                               failing_checks=[] if t != "B.NS" else ["ROCE"])

    out = run_batch(universe, analyze_fn, quality_fn, top_n=10)
    assert out["considered"] == 3
    assert out["gate_failed"] == 1
    assert out["scored"] == 3                # B is scored now, not skipped
    assert [p["ticker"] for p in out["picks"]] == ["A.NS", "B.NS", "C.NS"]
    # B still ranks, but carries the informational gate badge.
    b = next(p for p in out["picks"] if p["ticker"] == "B.NS")
    assert b["quality_gate_passed"] is False


def test_run_batch_tolerates_errors():
    def analyze_fn(t):
        if t == "BAD.NS":
            raise RuntimeError("fetch failed")
        return _analysis(t, 75, fair_value=100, price=50)

    out = run_batch(["GOOD.NS", "BAD.NS"], analyze_fn, top_n=10)
    assert out["errored"] == 1
    assert out["scored"] == 1
    assert out["picks"][0]["ticker"] == "GOOD.NS"


def test_run_batch_drops_unscored_analyses():
    def analyze_fn(t):
        return _analysis(t, None, fair_value=100)  # no score
    out = run_batch(["A.NS", "B.NS"], analyze_fn, top_n=10)
    assert out["scored"] == 0 and out["picks"] == []
