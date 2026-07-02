"""The valuation method router (ORVE roadmap §3.1 / §6.1–6.2).

Classifies a business into an archetype and maps it to a primary method plus a
cross-check. The deterministic classifier here is the *default*; the LLM may
propose an archetype and the user may override it (§6.1) — both just pass a
different Archetype into `route`.

Applicability gates refuse rather than fudge (§3.2): a bank is never DCF'd or
EV/EBITDA'd; a loss-maker has DCF and trailing-PE disabled with a reason. A
disabled method is reported absent-with-reason, never weight-redistributed.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Archetype(str, Enum):
    SINGLE_BUSINESS = "single_business"   # industrial / IT
    FRANCHISE = "franchise"               # profitable, stable margins
    MULTI_SEGMENT = "multi_segment"       # platform / conglomerate
    ANNUITY_INFRA = "annuity_infra"       # capital-intensive annuity
    BANK = "bank"
    LOSS_MAKER = "loss_maker"


# archetype -> (primary method, cross-check method, one-line key inputs)
ROUTER_MAP: dict[Archetype, dict] = {
    Archetype.MULTI_SEGMENT: {"primary": "sotp", "cross_check": "blended_pe_sanity",
                              "inputs": "segment splits, per-segment discount sliders, comparables"},
    Archetype.FRANCHISE: {"primary": "peer_pe", "cross_check": "dcf",
                          "inputs": "target PE, peer set, forward EPS, premium/discount"},
    Archetype.ANNUITY_INFRA: {"primary": "ev_ebitda", "cross_check": "reverse_dcf",
                              "inputs": "target multiple, run-rate year, WACC, Kd, D/E, net debt, discount-back period"},
    Archetype.BANK: {"primary": "pb_roe", "cross_check": "ddm",
                     "inputs": "RoE, cost of equity, book value"},
    Archetype.SINGLE_BUSINESS: {"primary": "dcf", "cross_check": "ev_ebitda",
                                "inputs": "growth taper, WACC, terminal growth"},
    Archetype.LOSS_MAKER: {"primary": "sotp", "cross_check": "ev_sales",
                           "inputs": "EV/Sales multiple or segment SoTP (DCF/PE disabled)"},
}


@dataclass
class RouterDecision:
    archetype: Archetype
    archetype_reason: str
    primary_method: str
    cross_check_method: str
    key_inputs: str
    # method -> {"enabled": bool, "reason": str}. Input-level gating still
    # happens inside each method; this captures archetype-level refusals.
    gates: dict

    def to_dict(self) -> dict:
        return {
            "archetype": self.archetype.value,
            "archetype_reason": self.archetype_reason,
            "primary_method": self.primary_method,
            "cross_check_method": self.cross_check_method,
            "key_inputs": self.key_inputs,
            "gates": self.gates,
        }


_LENDER_INDUSTRY_KEYWORDS = (
    "bank", "regional", "credit", "nbfc", "finance", "financial", "capital markets",
    "asset management", "insurance", "mortgage", "shadow",
)


def classify(sector: str | None, industry: str | None, is_loss_maker: bool, n_segments: int = 1) -> tuple[Archetype, str]:
    """Deterministic default classification. Order matters: bank/financial
    before loss-maker (a loss-making lender is still valued on P/B), segments
    before the single-business fallback.

    The "bank" archetype (P/B × RoE) covers financial institutions broadly —
    banks, NBFCs, insurers, asset managers — not just literal banks. A lender's
    "debt" (deposits, borrowings funding loans) is its raw material, not
    leverage in the enterprise-value sense, so EV-based and DCF methods are
    equally meaningless for an NBFC as for a bank."""
    s = (sector or "").lower()
    ind = (industry or "").lower()

    is_financial_institution = "financial" in s and (any(k in ind for k in _LENDER_INDUSTRY_KEYWORDS) or ind == "")
    if is_financial_institution:
        return Archetype.BANK, "financial institution (bank/NBFC/insurer/asset manager) — EV is meaningless; valued on P/B × RoE"
    if n_segments and n_segments > 1:
        return Archetype.MULTI_SEGMENT, f"user defined {n_segments} segments — valued sum-of-the-parts"
    if is_loss_maker:
        return Archetype.LOSS_MAKER, "negative profit / no positive FCF — DCF and trailing-PE do not apply"
    if s in {"utilities", "energy"} or any(k in ind for k in ["power", "renewable", "utilit", "infrastructure", "oil & gas"]):
        return Archetype.ANNUITY_INFRA, "capital-intensive annuity — valued on EV/EBITDA with a reverse-DCF cross-check"
    return Archetype.SINGLE_BUSINESS, "single profitable business — valued on DCF with multiples cross-check"


def _gate(enabled: bool, reason: str = "") -> dict:
    return {"enabled": enabled, "reason": reason}


def _gates(archetype: Archetype, is_loss_maker: bool) -> dict:
    """Archetype-level method gates. enabled True = method allowed to run;
    False with a reason = refused regardless of inputs."""
    gates = {m: _gate(True) for m in ("dcf", "peer_pe", "sotp", "ev_ebitda", "pb_roe")}

    if archetype == Archetype.BANK:
        gates["dcf"] = _gate(False, "a bank's cash flows fund lending, not owners — DCF doesn't apply")
        gates["ev_ebitda"] = _gate(False, "enterprise value is meaningless for a bank (deposits aren't 'debt')")
    if is_loss_maker or archetype == Archetype.LOSS_MAKER:
        gates["dcf"] = _gate(False, "no positive, projectable free cash flow to discount")
        gates["peer_pe"] = _gate(False, "trailing/forward earnings are negative — P/E does not apply")
    return gates


def route(
    sector: str | None,
    industry: str | None,
    is_loss_maker: bool,
    n_segments: int = 1,
    override: Archetype | None = None,
) -> RouterDecision:
    """Classify (or accept an override) and produce the routing decision."""
    if override is not None:
        archetype = override
        reason = "archetype overridden by user/LLM"
    else:
        archetype, reason = classify(sector, industry, is_loss_maker, n_segments)

    mapping = ROUTER_MAP[archetype]
    return RouterDecision(
        archetype=archetype,
        archetype_reason=reason,
        primary_method=mapping["primary"],
        cross_check_method=mapping["cross_check"],
        key_inputs=mapping["inputs"],
        gates=_gates(archetype, is_loss_maker),
    )
