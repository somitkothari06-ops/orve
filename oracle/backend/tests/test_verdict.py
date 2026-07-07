"""Direct tests for the verdict brain (score.py) — the BUY/WATCH/AVOID logic.

Locks in the two governing rules on top of the score thresholds:
1. Critical flags (cash burn, loss-making, 3yr profit decline, dangerous
   leverage) veto to AVOID regardless of score — via STRUCTURED flags marked at
   creation, so rewording a message can never silently kill the veto.
2. Low data confidence caps a would-be BUY at WATCH — we never make the
   highest-conviction call on thin data.
"""

from app.intelligence.score import _extract_flags, _verdict


# ── verdict thresholds ────────────────────────────────────────────────────────

def test_score_thresholds():
    assert _verdict(85.0, []) == "BUY"
    assert _verdict(70.0, []) == "BUY"     # boundary
    assert _verdict(69.9, []) == "WATCH"
    assert _verdict(50.0, []) == "WATCH"   # boundary
    assert _verdict(49.9, []) == "AVOID"


def test_critical_flag_vetoes_any_score():
    assert _verdict(95.0, ["Loss-making company — no earnings base for valuation"]) == "AVOID"


def test_low_confidence_caps_buy_at_watch():
    assert _verdict(85.0, [], confidence_level="low") == "WATCH"
    # medium/high confidence keep the BUY
    assert _verdict(85.0, [], confidence_level="medium") == "BUY"
    assert _verdict(85.0, [], confidence_level="high") == "BUY"
    # the cap never UPGRADES anything
    assert _verdict(55.0, [], confidence_level="low") == "WATCH"
    assert _verdict(30.0, [], confidence_level="low") == "AVOID"


def test_low_confidence_does_not_override_critical_veto():
    assert _verdict(85.0, ["x"], confidence_level="low") == "AVOID"


# ── structured critical flags ─────────────────────────────────────────────────

def _analysis(**over):
    base = {"fundamentals": {}, "blended": {}, "_screener_fundamentals_raw": {}}
    base.update(over)
    return base


def test_loss_maker_and_cash_burn_marked_critical():
    fin = {"cfo_series": [-100.0], "profit_series": [-50.0], "sales_series": []}
    red, green, critical = _extract_flags(_analysis(), fin, {})
    assert len(critical) == 2  # cash burn + loss-making
    assert all(c in red for c in critical)


def test_declining_profits_marked_critical():
    # profit_series is most-recent-first: 100 < 150 < 200 = declining 3yrs
    fin = {"cfo_series": [500.0], "profit_series": [100.0, 150.0, 200.0], "sales_series": []}
    red, green, critical = _extract_flags(_analysis(), fin, {})
    assert any("declining" in c for c in critical)


def test_dangerous_leverage_critical_but_not_for_banks():
    a = _analysis(fundamentals={"debt_to_equity": 250.0})  # 2.5x, yfinance %-form
    red, green, critical = _extract_flags(a, None, {})
    assert any("leverage" in c.lower() for c in critical)
    bank = _analysis(fundamentals={"debt_to_equity": 250.0}, is_financial_institution=True)
    _, _, critical_bank = _extract_flags(bank, None, {})
    assert critical_bank == []


def test_overvaluation_and_pledge_are_red_but_not_critical():
    a = _analysis(blended={"upside_pct_base": -35.0},
                  _screener_fundamentals_raw={"pledged_pct": 20.0})
    red, green, critical = _extract_flags(a, None, {})
    assert len(red) == 2
    assert critical == []  # cautionary, not verdict-vetoing


def test_healthy_company_no_flags():
    fin = {"cfo_series": [500.0], "profit_series": [300.0, 250.0, 200.0], "sales_series": []}
    red, green, critical = _extract_flags(_analysis(), fin, {})
    assert red == [] and critical == []
