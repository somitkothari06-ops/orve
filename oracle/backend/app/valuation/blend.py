"""Blend DCF and multiples-implied value into one intrinsic value range,
using user-editable weights, and flag margin of safety."""

from dataclasses import dataclass

from app.valuation.dcf import DCFScenarios
from app.valuation.multiples import MultiplesSnapshot

MARGIN_OF_SAFETY_THRESHOLD = 0.40


@dataclass
class BlendWeights:
    dcf_weight: float = 0.6
    multiples_weight: float = 0.4

    def normalized(self) -> "BlendWeights":
        total = self.dcf_weight + self.multiples_weight
        if total <= 0:
            raise ValueError("Weights must sum to a positive number")
        return BlendWeights(self.dcf_weight / total, self.multiples_weight / total)


@dataclass
class BlendedValue:
    bear: float
    base: float
    bull: float
    current_price: float
    upside_pct_base: float
    margin_of_safety_pct: float
    margin_of_safety_flag: bool


def _blend_one(dcf_value: float, multiples_value: float | None, weights: BlendWeights) -> float:
    if multiples_value is None:
        return dcf_value
    w = weights.normalized()
    return dcf_value * w.dcf_weight + multiples_value * w.multiples_weight


def blend_valuation(
    dcf_scenarios: DCFScenarios | None,
    multiples: MultiplesSnapshot,
    weights: BlendWeights,
    current_price: float,
) -> BlendedValue:
    mv = multiples.implied_value_per_share
    if dcf_scenarios is None:
        # DCF unavailable — fall back to multiples-only implied value, or price as placeholder
        fallback = mv if mv is not None else current_price
        bear, base, bull = fallback, fallback, fallback
    else:
        bear = _blend_one(dcf_scenarios.bear.intrinsic_value_per_share, mv, weights)
        base = _blend_one(dcf_scenarios.base.intrinsic_value_per_share, mv, weights)
        bull = _blend_one(dcf_scenarios.bull.intrinsic_value_per_share, mv, weights)

    upside_pct_base = (base - current_price) / current_price * 100
    margin_of_safety_pct = (base - current_price) / base * 100 if base else 0.0

    return BlendedValue(
        bear=bear,
        base=base,
        bull=bull,
        current_price=current_price,
        upside_pct_base=upside_pct_base,
        margin_of_safety_pct=margin_of_safety_pct,
        margin_of_safety_flag=margin_of_safety_pct >= MARGIN_OF_SAFETY_THRESHOLD * 100,
    )
