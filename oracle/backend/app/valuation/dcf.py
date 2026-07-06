"""Discounted cash flow valuation.

Every assumption is a named, documented parameter with a sane default.
Nothing here is hidden inside a magic constant — change the dataclass
fields to flex the model. All output is deterministic: identical inputs
always produce identical outputs.
"""

from dataclasses import dataclass


@dataclass
class DCFAssumptions:
    """All DCF assumptions, explicit and editable.

    fcf0: most recent trailing free cash flow (absolute currency units).
    initial_growth_rate: FCF growth rate applied in year 1, before tapering.
    terminal_growth_rate: perpetual growth rate used in the Gordon-growth
        terminal value and as the growth rate FCF tapers toward by the
        final projection year.
    wacc: weighted average cost of capital, used as the discount rate.
    projection_years: number of explicit forecast years before the
        terminal value kicks in.
    net_debt: total debt minus cash, subtracted from enterprise value to
        reach equity value.
    shares_outstanding: diluted shares outstanding, to convert equity
        value into a per-share intrinsic value.
    """

    fcf0: float
    initial_growth_rate: float = 0.10
    terminal_growth_rate: float = 0.04
    wacc: float = 0.11
    projection_years: int = 5
    net_debt: float = 0.0
    shares_outstanding: float = 1.0


@dataclass
class DCFResult:
    assumptions: DCFAssumptions
    projected_fcf: list[float]
    discounted_fcf: list[float]
    terminal_value: float
    discounted_terminal_value: float
    enterprise_value: float
    equity_value: float
    intrinsic_value_per_share: float


def _tapered_growth_rates(initial_rate: float, terminal_rate: float, years: int) -> list[float]:
    """Linearly taper the FCF growth rate from initial_rate down to
    terminal_rate over `years` steps, so the final explicit year's growth
    rate is close to the terminal rate used for the perpetuity — avoiding
    a discontinuous jump at the terminal-value boundary."""
    if years == 1:
        return [terminal_rate]
    step = (initial_rate - terminal_rate) / (years - 1)
    return [initial_rate - step * i for i in range(years)]


def run_dcf(assumptions: DCFAssumptions) -> DCFResult:
    if assumptions.wacc <= assumptions.terminal_growth_rate:
        raise ValueError("WACC must exceed terminal growth rate for a finite terminal value")

    growth_rates = _tapered_growth_rates(
        assumptions.initial_growth_rate, assumptions.terminal_growth_rate, assumptions.projection_years
    )

    projected_fcf: list[float] = []
    fcf = assumptions.fcf0
    for g in growth_rates:
        fcf = fcf * (1 + g)
        projected_fcf.append(fcf)

    discounted_fcf = [
        cash_flow / (1 + assumptions.wacc) ** year
        for year, cash_flow in enumerate(projected_fcf, start=1)
    ]

    terminal_value = (
        projected_fcf[-1]
        * (1 + assumptions.terminal_growth_rate)
        / (assumptions.wacc - assumptions.terminal_growth_rate)
    )
    discounted_terminal_value = terminal_value / (1 + assumptions.wacc) ** assumptions.projection_years

    enterprise_value = sum(discounted_fcf) + discounted_terminal_value
    equity_value = enterprise_value - assumptions.net_debt
    intrinsic_value_per_share = equity_value / assumptions.shares_outstanding

    return DCFResult(
        assumptions=assumptions,
        projected_fcf=projected_fcf,
        discounted_fcf=discounted_fcf,
        terminal_value=terminal_value,
        discounted_terminal_value=discounted_terminal_value,
        enterprise_value=enterprise_value,
        equity_value=equity_value,
        intrinsic_value_per_share=intrinsic_value_per_share,
    )


@dataclass
class DCFScenarios:
    bear: DCFResult
    base: DCFResult
    bull: DCFResult


def run_dcf_scenarios(
    base_assumptions: DCFAssumptions,
    wacc_flex: float = 0.01,
    terminal_growth_flex: float = 0.015,
    min_spread: float = 0.005,
) -> DCFScenarios:
    """Bear = WACC +flex, TGR -flex. Bull = WACC -flex, TGR +flex.

    Scenario TGRs are clamped so that WACC − TGR >= min_spread, preventing
    the Gordon-growth denominator from going to zero or negative when the base
    spread is narrow. The base case is never clamped (that guard lives in
    value_dcf / run_dcf); only the perturbed scenarios are protected here.
    """
    bear_wacc = base_assumptions.wacc + wacc_flex
    bear_tgr = base_assumptions.terminal_growth_rate - terminal_growth_flex
    bear_tgr = min(bear_tgr, bear_wacc - min_spread)

    bull_wacc = base_assumptions.wacc - wacc_flex
    bull_tgr = base_assumptions.terminal_growth_rate + terminal_growth_flex
    bull_tgr = min(bull_tgr, bull_wacc - min_spread)

    bear = DCFAssumptions(
        **{**base_assumptions.__dict__, "wacc": bear_wacc, "terminal_growth_rate": bear_tgr}
    )
    bull = DCFAssumptions(
        **{**base_assumptions.__dict__, "wacc": bull_wacc, "terminal_growth_rate": bull_tgr}
    )
    return DCFScenarios(
        bear=run_dcf(bear),
        base=run_dcf(base_assumptions),
        bull=run_dcf(bull),
    )
