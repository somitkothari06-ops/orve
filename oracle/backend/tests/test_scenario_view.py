"""Scenario-view tests: falsifiers must be derived deterministically from the
actual assumption deltas already used to build bear/base/bull (never a guessed
price), and probability weights must always carry the illustrative-only label."""

import pytest

from app.valuation.dcf import DCFAssumptions, run_dcf_scenarios
from app.valuation.scenario_view import build_scenario_view


def _scenarios(wacc_flex=0.01, terminal_growth_flex=0.015):
    base = DCFAssumptions(fcf0=100, initial_growth_rate=0.1, terminal_growth_rate=0.04, wacc=0.11)
    return run_dcf_scenarios(base, wacc_flex=wacc_flex, terminal_growth_flex=terminal_growth_flex)


def test_probability_weights_sum_to_one_and_are_illustrative():
    view = build_scenario_view(_scenarios())
    total = view.bear.probability_weight + view.base.probability_weight + view.bull.probability_weight
    assert abs(total - 1.0) < 1e-9
    assert "not a calibrated" in view.probability_disclaimer.lower()


def test_bear_falsifiers_reference_the_actual_wacc_and_growth_deltas():
    view = build_scenario_view(_scenarios(wacc_flex=0.02, terminal_growth_flex=0.01))
    assert view.bear.wacc_delta_vs_base == pytest.approx(0.02)
    assert view.bear.terminal_growth_delta_vs_base == pytest.approx(-0.01)
    text = " ".join(view.bear.falsifiers)
    assert "2.0 percentage points" in text
    assert "1.0 percentage points" in text


def test_bull_falsifiers_reference_the_actual_wacc_and_growth_deltas():
    view = build_scenario_view(_scenarios(wacc_flex=0.015, terminal_growth_flex=0.02))
    assert view.bull.wacc_delta_vs_base == pytest.approx(-0.015)
    assert view.bull.terminal_growth_delta_vs_base == pytest.approx(0.02)
    text = " ".join(view.bull.falsifiers)
    assert "1.5 percentage points" in text
    assert "2.0 percentage points" in text


def test_base_case_always_carries_a_revisit_falsifier():
    view = build_scenario_view(_scenarios())
    assert len(view.base.falsifiers) == 1
    assert "revisited" in view.base.falsifiers[0].lower()


def test_no_falsifier_invents_a_price_or_number_outside_the_assumptions():
    """Falsifier text must only ever reference WACC/growth deltas already
    computed — never a price, percentage upside, or any other invented figure."""
    view = build_scenario_view(_scenarios())
    for narrative in (view.bear, view.base, view.bull):
        for f in narrative.falsifiers:
            assert "INR" not in f and "$" not in f and "₹" not in f
