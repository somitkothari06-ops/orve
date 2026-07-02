"""Hand-checkable DCF tests: numbers here are computed by hand below the
assertions so a human can verify the formula independently of the code."""

import math

from app.valuation.dcf import DCFAssumptions, run_dcf, run_dcf_scenarios


def test_flat_growth_matches_hand_calculation():
    """No growth, no taper: every year's FCF is fcf0, discounted at a flat
    rate. Hand calc with fcf0=100, wacc=0.10, tgr=0.0, 2 years:
      PV(y1) = 100 / 1.10        = 90.9090...
      PV(y2) = 100 / 1.10**2     = 82.6446...
      TV      = 100 * 1.0 / (0.10 - 0.0) = 1000
      PV(TV)  = 1000 / 1.10**2   = 826.446...
      EV      = 90.909 + 82.645 + 826.446 = 1000.0
    """
    assumptions = DCFAssumptions(
        fcf0=100,
        initial_growth_rate=0.0,
        terminal_growth_rate=0.0,
        wacc=0.10,
        projection_years=2,
        net_debt=0,
        shares_outstanding=1,
    )
    result = run_dcf(assumptions)

    assert math.isclose(result.discounted_fcf[0], 100 / 1.10, rel_tol=1e-9)
    assert math.isclose(result.discounted_fcf[1], 100 / 1.10**2, rel_tol=1e-9)
    assert math.isclose(result.terminal_value, 1000.0, rel_tol=1e-9)
    assert math.isclose(result.enterprise_value, 1000.0, rel_tol=1e-6)
    assert math.isclose(result.intrinsic_value_per_share, 1000.0, rel_tol=1e-6)


def test_net_debt_and_shares_reduce_per_share_value():
    assumptions = DCFAssumptions(
        fcf0=100,
        initial_growth_rate=0.0,
        terminal_growth_rate=0.0,
        wacc=0.10,
        projection_years=2,
        net_debt=200,
        shares_outstanding=10,
    )
    result = run_dcf(assumptions)
    # enterprise value is 1000 as above; equity value = 1000 - 200 = 800;
    # per share = 800 / 10 = 80
    assert math.isclose(result.enterprise_value, 1000.0, rel_tol=1e-6)
    assert math.isclose(result.equity_value, 800.0, rel_tol=1e-6)
    assert math.isclose(result.intrinsic_value_per_share, 80.0, rel_tol=1e-6)


def test_wacc_must_exceed_terminal_growth():
    assumptions = DCFAssumptions(fcf0=100, wacc=0.05, terminal_growth_rate=0.05)
    try:
        run_dcf(assumptions)
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_bear_base_bull_ordering():
    """Bear (higher WACC, lower TGR) must value lower than base, which
    must value lower than bull (lower WACC, higher TGR) — discounting
    more heavily and assuming less growth can only reduce value."""
    base = DCFAssumptions(fcf0=100, initial_growth_rate=0.08, terminal_growth_rate=0.04, wacc=0.11)
    scenarios = run_dcf_scenarios(base, wacc_flex=0.01, terminal_growth_flex=0.015)

    assert scenarios.bear.intrinsic_value_per_share < scenarios.base.intrinsic_value_per_share
    assert scenarios.base.intrinsic_value_per_share < scenarios.bull.intrinsic_value_per_share


def test_growth_taper_reaches_terminal_rate_at_final_year():
    """With initial=0.10 and terminal=0.04 over 5 years, the growth rate
    applied in year 5 should equal the terminal rate exactly (linear taper
    endpoint), per the tapering formula's hand calculation:
      step = (0.10 - 0.04) / (5 - 1) = 0.015
      rates = [0.10, 0.085, 0.07, 0.055, 0.04]
    """
    from app.valuation.dcf import _tapered_growth_rates

    rates = _tapered_growth_rates(0.10, 0.04, 5)
    expected = [0.10, 0.085, 0.07, 0.055, 0.04]
    for actual, exp in zip(rates, expected):
        assert math.isclose(actual, exp, rel_tol=1e-9)
