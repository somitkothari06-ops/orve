"""Scenario view (§8): extend bear/base/bull into something a reader can
reason about and check, without ever guessing a price.

Two honesty rules drive this module:
  1. The bear/base/bull spread already comes from flexing valuation inputs
     (WACC, terminal growth rate) in app/valuation/dcf.py — never from
     picking target prices. This module narrates that spread; it doesn't
     create a new one.
  2. Probabilities attached to bear/base/bull are illustrative weights for
     showing the *shape* of a distribution (e.g. a symmetric central case),
     not a calibrated forecast — labelled as such everywhere they appear.
     Falsifiers are templated deterministically from the actual assumption
     deltas already computed, never invented or pulled from an LLM.
"""

from dataclasses import dataclass

from app.valuation.dcf import DCFScenarios

ILLUSTRATIVE_WEIGHTS = {"bear": 0.25, "base": 0.5, "bull": 0.25}

PROBABILITY_DISCLAIMER = (
    "These weights are an illustrative, symmetric split to show the shape of "
    "the range — not a calibrated or fitted probability. Nothing in this tool "
    "estimates how likely each case actually is."
)


@dataclass
class ScenarioNarrative:
    label: str
    probability_weight: float
    wacc: float
    terminal_growth_rate: float
    wacc_delta_vs_base: float
    terminal_growth_delta_vs_base: float
    falsifiers: list[str]


@dataclass
class ScenarioView:
    bear: ScenarioNarrative
    base: ScenarioNarrative
    bull: ScenarioNarrative
    probability_disclaimer: str = PROBABILITY_DISCLAIMER


def _falsifiers_for_bear(wacc_delta: float, tgr_delta: float) -> list[str]:
    out = []
    if wacc_delta > 0:
        out.append(
            f"This case assumes the cost of capital rises by {wacc_delta * 100:.1f} "
            "percentage points above the base case. If credit spreads or rates ease "
            "instead of tightening, this bear case is too pessimistic."
        )
    if tgr_delta < 0:
        out.append(
            f"This case assumes perpetual growth slows by {abs(tgr_delta) * 100:.1f} "
            "percentage points versus the base case. If reported revenue growth holds "
            "at or above the base case's terminal rate for several consecutive "
            "quarters, this bear case is invalidated."
        )
    return out


def _falsifiers_for_bull(wacc_delta: float, tgr_delta: float) -> list[str]:
    out = []
    if wacc_delta < 0:
        out.append(
            f"This case assumes the cost of capital falls by {abs(wacc_delta) * 100:.1f} "
            "percentage points below the base case. If funding costs rise instead, "
            "this bull case is too optimistic."
        )
    if tgr_delta > 0:
        out.append(
            f"This case assumes perpetual growth accelerates by {tgr_delta * 100:.1f} "
            "percentage points versus the base case. If reported revenue growth falls "
            "at or below the base case's terminal rate for several consecutive "
            "quarters, this bull case is invalidated."
        )
    return out


def build_scenario_view(scenarios: DCFScenarios) -> ScenarioView:
    base_wacc = scenarios.base.assumptions.wacc
    base_tgr = scenarios.base.assumptions.terminal_growth_rate

    bear_wacc_delta = scenarios.bear.assumptions.wacc - base_wacc
    bear_tgr_delta = scenarios.bear.assumptions.terminal_growth_rate - base_tgr
    bull_wacc_delta = scenarios.bull.assumptions.wacc - base_wacc
    bull_tgr_delta = scenarios.bull.assumptions.terminal_growth_rate - base_tgr

    bear = ScenarioNarrative(
        label="bear",
        probability_weight=ILLUSTRATIVE_WEIGHTS["bear"],
        wacc=scenarios.bear.assumptions.wacc,
        terminal_growth_rate=scenarios.bear.assumptions.terminal_growth_rate,
        wacc_delta_vs_base=bear_wacc_delta,
        terminal_growth_delta_vs_base=bear_tgr_delta,
        falsifiers=_falsifiers_for_bear(bear_wacc_delta, bear_tgr_delta),
    )
    base = ScenarioNarrative(
        label="base",
        probability_weight=ILLUSTRATIVE_WEIGHTS["base"],
        wacc=base_wacc,
        terminal_growth_rate=base_tgr,
        wacc_delta_vs_base=0.0,
        terminal_growth_delta_vs_base=0.0,
        falsifiers=[
            "The base case is the central estimate, not a guarantee — if reported "
            "results diverge meaningfully from either the bear or bull assumptions "
            "above for multiple quarters, the base case itself should be revisited."
        ],
    )
    bull = ScenarioNarrative(
        label="bull",
        probability_weight=ILLUSTRATIVE_WEIGHTS["bull"],
        wacc=scenarios.bull.assumptions.wacc,
        terminal_growth_rate=scenarios.bull.assumptions.terminal_growth_rate,
        wacc_delta_vs_base=bull_wacc_delta,
        terminal_growth_delta_vs_base=bull_tgr_delta,
        falsifiers=_falsifiers_for_bull(bull_wacc_delta, bull_tgr_delta),
    )
    return ScenarioView(bear=bear, base=base, bull=bull)
