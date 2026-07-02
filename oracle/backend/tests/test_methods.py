"""Valuation-method tests (§3.3 / §6.7): each branch reproduced by hand."""

import math

from app.valuation.methods import (
    DCFInputs,
    EVEBITDAInputs,
    PBRoEInputs,
    PeerPEInputs,
    Segment,
    SoTPInputs,
    value_dcf,
    value_ev_ebitda,
    value_pb_roe,
    value_peer_pe,
    value_sotp,
)


# --- DCF --------------------------------------------------------------------
def test_dcf_runs_and_orders_scenarios():
    r = value_dcf(DCFInputs(fcf0=100.0, net_debt=0.0, shares=10.0, wacc=0.11, terminal_growth_rate=0.04))
    assert r.applicable
    assert r.per_share.bear < r.per_share.base < r.per_share.bull


def test_dcf_disabled_for_loss_maker():
    r = value_dcf(DCFInputs(fcf0=-50.0, net_debt=0.0, shares=10.0))
    assert not r.applicable
    assert "positive" in r.na_reason


# --- Peer-PE ----------------------------------------------------------------
def test_peer_pe_is_target_pe_times_eps():
    r = value_peer_pe(PeerPEInputs(forward_eps=80.0, peer_avg_forward_pe=20.0, premium_discount=0.0, pe_flex=0.15))
    # target PE = 20 ; base = 20 × 80 = 1600
    assert math.isclose(r.per_share.base, 1600.0)
    assert math.isclose(r.per_share.bear, 20 * 0.85 * 80.0)
    assert math.isclose(r.per_share.bull, 20 * 1.15 * 80.0)


def test_peer_pe_premium_applies():
    r = value_peer_pe(PeerPEInputs(forward_eps=50.0, peer_avg_forward_pe=18.0, premium_discount=0.10))
    # target PE = 18 × 1.10 = 19.8 ; base = 19.8 × 50 = 990
    assert math.isclose(r.detail["target_pe"], 19.8)
    assert math.isclose(r.per_share.base, 990.0)


def test_peer_pe_na_without_peers():
    r = value_peer_pe(PeerPEInputs(forward_eps=50.0, peer_avg_forward_pe=None))
    assert not r.applicable


# --- SoTP -------------------------------------------------------------------
def test_sotp_sums_segments_less_net_debt_per_share():
    segs = [
        Segment("A", metric_value=1000.0, metric_type="ev_ebitda", comparable_multiple=10.0, discount=0.0),
        Segment("B", metric_value=500.0, metric_type="ev_sales", comparable_multiple=4.0, discount=0.20),
    ]
    # EV = 1000×10 + 500×4×0.8 = 10,000 + 1,600 = 11,600 ; − net debt 600 = 11,000 ; ÷ 100 = 110
    r = value_sotp(SoTPInputs(segments=segs, net_debt=600.0, shares=100.0))
    assert r.applicable
    assert math.isclose(r.per_share.base, 110.0)
    assert math.isclose(r.detail["total_ev"], 11_600.0)
    # % of EV ties out
    assert math.isclose(sum(s["pct_of_ev"] for s in r.detail["segments"]), 1.0)


def test_sotp_single_segment_collapses():
    segs = [Segment("Whole", metric_value=2000.0, metric_type="ev_ebitda", comparable_multiple=12.0)]
    r = value_sotp(SoTPInputs(segments=segs, net_debt=0.0, shares=10.0))
    # EV 24,000 ÷ 10 = 2,400
    assert math.isclose(r.per_share.base, 2400.0)


# --- EV/EBITDA + reverse-DCF ------------------------------------------------
def test_ev_ebitda_discounts_future_value_back():
    r = value_ev_ebitda(EVEBITDAInputs(
        run_rate_ebitda=1000.0, run_rate_year=2029, target_multiple=10.0, net_debt=2000.0, shares=100.0,
        discount_back_rate=0.12, discount_back_years=3,
    ))
    # future EV = 10,000 ; future equity = 8,000 ; today = 8000 / 1.12^3 ; ÷ 100
    expected = (8000.0 / (1.12 ** 3)) / 100.0
    assert math.isclose(r.per_share.base, expected)


def test_ev_ebitda_reverse_dcf_gap_shown():
    r = value_ev_ebitda(EVEBITDAInputs(
        run_rate_ebitda=1000.0, run_rate_year=2029, target_multiple=12.0, net_debt=0.0, shares=100.0,
        discount_back_rate=0.12, discount_back_years=2, fcf_conversion=0.55, rdcf_wacc=0.11, rdcf_growth=0.04,
    ))
    implied = 0.55 * 1.04 / (0.11 - 0.04)
    assert math.isclose(r.detail["reverse_dcf_implied_multiple"], implied)
    assert math.isclose(r.detail["target_vs_implied_gap"], 12.0 - implied)
    assert r.detail["gap_note"]


# --- P/B × RoE --------------------------------------------------------------
def test_pb_roe_excess_return_formula():
    r = value_pb_roe(PBRoEInputs(book_value_per_share=500.0, sustainable_roe=0.16, cost_of_equity=0.13, growth=0.05))
    # justified P/B = (0.16-0.05)/(0.13-0.05) = 0.11/0.08 = 1.375 ; value = 500 × 1.375 = 687.5
    assert math.isclose(r.detail["justified_pb"], 1.375)
    assert math.isclose(r.per_share.base, 687.5)


def test_pb_roe_na_without_book_value():
    r = value_pb_roe(PBRoEInputs(book_value_per_share=None, sustainable_roe=0.16, cost_of_equity=0.13))
    assert not r.applicable
