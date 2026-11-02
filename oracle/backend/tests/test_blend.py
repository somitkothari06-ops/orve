"""The blend must weight DCF and multiples correctly, normalize weights, and
flag margin of safety by tier (thin <15% / reasonable 15-30% / strong 30%+)."""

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


def test_margin_of_safety_flag_tiers():
    scen = _scenarios()
    # base intrinsic via multiples-only = 1000.
    # MOS = 30% -> "strong" tier -> flagged.
    strong = blend_valuation(scen, _multiples(1000.0), BlendWeights(0, 1), current_price=700.0)
    assert strong.margin_of_safety_flag
    assert strong.margin_of_safety_tier == "strong"
    # MOS = 10% -> "thin" tier -> not flagged.
    thin = blend_valuation(scen, _multiples(1000.0), BlendWeights(0, 1), current_price=900.0)
    assert not thin.margin_of_safety_flag
    assert thin.margin_of_safety_tier == "thin"


def test_upside_sign_matches_price_vs_value():
    scen = _scenarios()
    cheap = blend_valuation(scen, _multiples(1000.0), BlendWeights(0, 1), current_price=500.0)
    rich = blend_valuation(scen, _multiples(1000.0), BlendWeights(0, 1), current_price=1500.0)
    assert cheap.upside_pct_base > 0
    assert rich.upside_pct_base < 0


# ── DCF sanity guard (currency/scale-error protection) ────────────────────────

from types import SimpleNamespace


def _fake_scenarios(base, bear=None, bull=None):
    """Duck-typed DCFScenarios with a chosen per-share base value."""
    mk = lambda v: SimpleNamespace(intrinsic_value_per_share=v)
    return SimpleNamespace(base=mk(base), bear=mk(bear if bear is not None else base * 0.9),
                           bull=mk(bull if bull is not None else base * 1.1))


def test_implausibly_low_dcf_is_excluded_from_blend():
    # The Infosys case: DCF ₹16 vs multiples ₹1490 (ratio ~0.01) -> drop the DCF.
    scen = _fake_scenarios(16.0)
    r = blend_valuation(scen, _multiples(1490.0), BlendWeights(0.6, 0.4), current_price=1042.0)
    assert r.dcf_excluded is True
    assert r.base == 1490.0  # valued on multiples alone, not dragged to ~600
    assert r.dcf_excluded_reason and "currency" in r.dcf_excluded_reason.lower()


def test_implausibly_high_dcf_is_excluded():
    scen = _fake_scenarios(6000.0)  # 6x the multiples value
    r = blend_valuation(scen, _multiples(1000.0), BlendWeights(0.6, 0.4), current_price=1000.0)
    assert r.dcf_excluded is True and r.base == 1000.0


def test_reasonable_dcf_disagreement_is_kept():
    # DCF ₹1200 vs multiples ₹1490 (ratio 0.8) is a real, allowed disagreement.
    scen = _fake_scenarios(1200.0)
    r = blend_valuation(scen, _multiples(1490.0), BlendWeights(0.6, 0.4), current_price=1042.0)
    assert r.dcf_excluded is False
    assert abs(r.base - (0.6 * 1200.0 + 0.4 * 1490.0)) < 0.01


def test_no_multiples_cannot_trigger_exclusion():
    # With no multiples value there's nothing to sanity-check against — keep DCF.
    scen = _fake_scenarios(16.0)
    r = blend_valuation(scen, _multiples(None), BlendWeights(0.6, 0.4), current_price=1042.0)
    assert r.dcf_excluded is False and r.base == 16.0
