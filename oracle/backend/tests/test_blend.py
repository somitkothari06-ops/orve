"""The blend must weight DCF and multiples correctly, normalize weights, and
flag margin of safety only past the user's 40% threshold."""

import math

from app.valuation.blend import BlendWeights, blend_valuation
from app.valuation.dcf import DCFAssumptions, run_dcf_scenarios
from app.valuation.multiples import MultiplesSnapshot


def _scenarios(base_value_driver: float = 100.0):
    """A simple DCF whose per-share output we can reason about. We only use
    its base/bear/bull ordering here, not exact figures."""
    base = DCFAssumptions(fcf0=base_value_driver, initial_growth_rate=0.05, terminal_growth_rate=0.03, wacc=0.10, shares_outstanding=1)
    return run_dcf_scenarios(base)


def _multiples(implied: float | None) -> MultiplesSnapshot:
    return MultiplesSnapshot(
        pe_current=20, pe_historical_avg=18, ev_ebitda_current=12, pb_current=3, pb_historical_avg=3, implied_value_per_share=implied
    )


def test_blend_is_weighted_average_of_methods():
    scen = _scenarios()
    dcf_base = scen.base.intrinsic_value_per_share
    mult_value = 500.0
    weights = BlendWeights(dcf_weight=0.5, multiples_weight=0.5)
    result = blend_valuation(scen, _multiples(mult_value), weights, current_price=300.0)
    assert math.isclose(result.base, 0.5 * dcf_base + 0.5 * mult_value, rel_tol=1e-9)


def test_weights_are_normalized():
    scen = _scenarios()
    mult_value = 500.0
    # 3:1 weights should give the same result as 0.75:0.25
    a = blend_valuation(scen, _multiples(mult_value), BlendWeights(3, 1), 300.0)
    b = blend_valuation(scen, _multiples(mult_value), BlendWeights(0.75, 0.25), 300.0)
    assert math.isclose(a.base, b.base, rel_tol=1e-12)


def test_missing_multiples_falls_back_to_dcf_only():
    scen = _scenarios()
    result = blend_valuation(scen, _multiples(None), BlendWeights(0.6, 0.4), 300.0)
    assert math.isclose(result.base, scen.base.intrinsic_value_per_share, rel_tol=1e-12)


def test_margin_of_safety_flag_at_40_percent():
    scen = _scenarios()
    # base intrinsic via multiples-only = 1000; price 590 -> MOS = 41% -> flagged
    flagged = blend_valuation(scen, _multiples(1000.0), BlendWeights(0, 1), current_price=590.0)
    assert flagged.margin_of_safety_flag
    # price 700 -> MOS = 30% -> not flagged
    not_flagged = blend_valuation(scen, _multiples(1000.0), BlendWeights(0, 1), current_price=700.0)
    assert not not_flagged.margin_of_safety_flag


def test_upside_sign_matches_price_vs_value():
    scen = _scenarios()
    cheap = blend_valuation(scen, _multiples(1000.0), BlendWeights(0, 1), current_price=500.0)
    rich = blend_valuation(scen, _multiples(1000.0), BlendWeights(0, 1), current_price=1500.0)
    assert cheap.upside_pct_base > 0
    assert rich.upside_pct_base < 0
