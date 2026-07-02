"""Shared-mechanics tests (§3.4): cross-check, MoS, sensitivity tornado."""

import math

from app.valuation.methods import DCFInputs, MethodResult, ValueRange, value_dcf
from app.valuation.workbench import (
    cross_check,
    margin_of_safety,
    reproducibility_snapshot,
    sensitivity_tornado,
)


def _mr(method, base, applicable=True, reason=None):
    pr = ValueRange(base * 0.85, base, base * 1.15) if applicable else None
    return MethodResult(method, method, applicable, pr, {}, {}, reason)


def test_cross_check_agree():
    cc = cross_check(_mr("dcf", 1000), _mr("ev_ebitda", 1050), tolerance_pct=15)
    assert cc["status"] == "agree"


def test_cross_check_diverge_explained():
    cc = cross_check(_mr("dcf", 1000), _mr("ev_ebitda", 1400), tolerance_pct=15)
    assert cc["status"] == "diverge"
    assert "disagree" in cc["note"]
    assert cc["gap_pct"] < 0  # primary below cross


def test_cross_check_handles_na_cross():
    cc = cross_check(_mr("dcf", 1000), _mr("ev_ebitda", 0, applicable=False, reason="no run-rate EBITDA"))
    assert cc["status"] == "cross_na"
    assert cc["primary_base"] == 1000


def test_margin_of_safety_flag_at_threshold():
    mos = margin_of_safety(current_price=600, base_value=1000, threshold_pct=40)
    assert math.isclose(mos["discount_pct"], 40.0)
    assert mos["flagged"]
    near = margin_of_safety(current_price=610, base_value=1000, threshold_pct=40)
    assert not near["flagged"]


def test_margin_of_safety_negative_when_overpriced():
    mos = margin_of_safety(current_price=1200, base_value=1000)
    assert mos["discount_pct"] < 0
    assert not mos["flagged"]


def test_sensitivity_tornado_orders_by_swing():
    base_inputs = DCFInputs(fcf0=100.0, net_debt=0.0, shares=10.0, wacc=0.11, terminal_growth_rate=0.04, initial_growth_rate=0.10)

    def value_fn(inp):
        r = value_dcf(inp)
        return r.per_share.base if r.applicable else None

    perturbations = [
        ("wacc", 0.10, 0.12),
        ("terminal_growth_rate", 0.03, 0.05),
        ("initial_growth_rate", 0.07, 0.13),
    ]
    out = sensitivity_tornado(base_inputs, value_fn, perturbations)
    swings = [r["swing"] for r in out["rows"]]
    assert swings == sorted(swings, reverse=True)  # biggest mover first
    assert all(r["swing"] >= 0 for r in out["rows"])
    assert out["base"] > 0


def test_reproducibility_snapshot_bundles_everything():
    snap = reproducibility_snapshot(
        "INFY.NS", {"revenue": {"value": 1}}, {"archetype": "single_business"}, {"wacc": 0.11}, "2026-06-28T00:00:00"
    )
    assert snap["ticker"] == "INFY.NS"
    assert snap["code_version"]
    assert snap["dataset"] and snap["router"] and snap["assumptions"]
