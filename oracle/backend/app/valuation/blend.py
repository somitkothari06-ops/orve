"""Blend DCF and multiples-implied value into one intrinsic value range,
using user-editable weights, and flag margin of safety."""

from dataclasses import dataclass

from app.valuation.dcf import DCFScenarios
from app.valuation.multiples import MultiplesSnapshot

# A flat 40% cutoff is Ben Graham deep-value tier — it fails almost every
# reasonably-priced business, which made ORVE's screens (Top Picks, the
# strict quality gate, Kelly position sizing) read as "everything is AVOID"
# regardless of how good the underlying business was. Retail investors care
# about SOME cushion, not the deep-discount-only bar; graduated tiers let a
# "reasonable margin" stock still register as worth watching instead of
# silently failing the same binary check as a stock with zero cushion.
MARGIN_OF_SAFETY_THRESHOLD = 0.40  # kept for back-compat call sites; prefer the tier
_MOS_TIER_THIN = 0.0
_MOS_TIER_REASONABLE = 0.15
_MOS_TIER_STRONG = 0.30


def margin_of_safety_tier(mos_pct: float | None) -> str:
    """thin (<15%) / reasonable (15-30%) / strong (30%+) / unknown."""
    if mos_pct is None:
        return "unknown"
    mos = mos_pct / 100
    if mos >= _MOS_TIER_STRONG:
        return "strong"
    if mos >= _MOS_TIER_REASONABLE:
        return "reasonable"
    return "thin"


@dataclass
class BlendWeights:
    dcf_weight: float = 0.6
    multiples_weight: float = 0.4

    def normalized(self) -> "BlendWeights":
        total = self.dcf_weight + self.multiples_weight
        if total <= 0:
            raise ValueError("Weights must sum to a positive number")
        return BlendWeights(self.dcf_weight / total, self.multiples_weight / total)


# A DCF per-share value this far out of line with the multiples value is almost
# never a real disagreement — it's a scale/currency/FCF error (e.g. ADR-currency
# confusion dividing cash flows by the FX rate, which made Infosys' DCF ~₹16
# instead of ~₹1,300). We refuse to let such a DCF drag the blended fair value.
_DCF_SANITY_LOW = 0.25   # DCF below 25% of the multiples value = implausible
_DCF_SANITY_HIGH = 4.0   # DCF above 4x the multiples value = implausible


@dataclass
class BlendedValue:
    bear: float | None
    base: float | None
    bull: float | None
    current_price: float
    upside_pct_base: float | None
    margin_of_safety_pct: float | None
    margin_of_safety_flag: bool
    dcf_excluded: bool = False          # DCF dropped from the blend as implausible
    dcf_excluded_reason: str | None = None
    margin_of_safety_tier: str = "unknown"  # thin / reasonable / strong / unknown


def _blend_one(dcf_value: float, multiples_value: float | None, weights: BlendWeights) -> float:
    if multiples_value is None:
        return dcf_value
    w = weights.normalized()
    return dcf_value * w.dcf_weight + multiples_value * w.multiples_weight


def _dcf_is_implausible(dcf_scenarios: DCFScenarios, mv: float | None) -> bool:
    """True when the DCF base value is wildly out of line with the multiples
    value — the signature of a scale/currency error, not a genuine view."""
    if mv is None or mv <= 0:
        return False
    dcf_base = dcf_scenarios.base.intrinsic_value_per_share
    if dcf_base is None or dcf_base <= 0:
        return True
    ratio = dcf_base / mv
    return ratio < _DCF_SANITY_LOW or ratio > _DCF_SANITY_HIGH


def blend_valuation(
    dcf_scenarios: DCFScenarios | None,
    multiples: MultiplesSnapshot,
    weights: BlendWeights,
    current_price: float,
) -> BlendedValue:
    mv = multiples.implied_value_per_share
    if dcf_scenarios is None and mv is None:
        # Neither DCF nor multiples available — return None values so the frontend
        # shows "Insufficient data" rather than the misleading "0% upside / fairly valued"
        # that current_price-as-fallback would produce.
        return BlendedValue(
            bear=None, base=None, bull=None,
            current_price=current_price,
            upside_pct_base=None, margin_of_safety_pct=None,
            margin_of_safety_flag=False,
            margin_of_safety_tier="unknown",
        )

    dcf_excluded = False
    dcf_excluded_reason = None
    if dcf_scenarios is not None and _dcf_is_implausible(dcf_scenarios, mv):
        dcf_excluded = True
        dcf_excluded_reason = (
            "DCF excluded from the blend — its per-share value is implausibly far "
            "from the multiples-based value, which usually signals a cash-flow or "
            "currency data error rather than a real view. Valued on multiples alone."
        )

    if dcf_scenarios is None or dcf_excluded:
        # DCF unavailable or excluded — use multiples only
        bear, base, bull = mv, mv, mv
    else:
        bear = _blend_one(dcf_scenarios.bear.intrinsic_value_per_share, mv, weights)
        base = _blend_one(dcf_scenarios.base.intrinsic_value_per_share, mv, weights)
        bull = _blend_one(dcf_scenarios.bull.intrinsic_value_per_share, mv, weights)

    upside_pct_base = (base - current_price) / current_price * 100 if base is not None else None
    margin_of_safety_pct = (base - current_price) / base * 100 if base else None
    tier = margin_of_safety_tier(margin_of_safety_pct)

    return BlendedValue(
        bear=bear,
        base=base,
        bull=bull,
        current_price=current_price,
        upside_pct_base=upside_pct_base,
        margin_of_safety_pct=margin_of_safety_pct,
        # "reasonable" (15%+) now counts as a pass, not just "strong" (30%+/
        # the old flat 40%) — a deep-value-only bar failed almost every
        # fairly-priced business regardless of quality.
        margin_of_safety_flag=tier in ("reasonable", "strong"),
        margin_of_safety_tier=tier,
        dcf_excluded=dcf_excluded,
        dcf_excluded_reason=dcf_excluded_reason,
    )
