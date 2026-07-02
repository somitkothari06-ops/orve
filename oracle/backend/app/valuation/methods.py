"""The five valuation method branches (ORVE roadmap §3.3 / §6.3).

All math is deterministic Python. Each method returns a MethodResult carrying
a bear/base/bull per-share range (never a single point), the named editable
assumptions, and method-specific working. A method that cannot run on the
available inputs returns applicable=False with a stated reason — it never
computes on a fabricated value (§3.2 / §4.9).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from app.valuation.dcf import DCFAssumptions, run_dcf_scenarios


@dataclass(frozen=True)
class ValueRange:
    bear: float
    base: float
    bull: float

    def to_dict(self) -> dict:
        return {"bear": self.bear, "base": self.base, "bull": self.bull}


@dataclass
class MethodResult:
    method: str
    label: str
    applicable: bool
    per_share: ValueRange | None
    assumptions: dict
    detail: dict
    na_reason: str | None = None

    def to_dict(self) -> dict:
        return {
            "method": self.method,
            "label": self.label,
            "applicable": self.applicable,
            "na_reason": self.na_reason,
            "per_share": self.per_share.to_dict() if self.per_share else None,
            "assumptions": self.assumptions,
            "detail": self.detail,
        }


def _na(method: str, label: str, reason: str, assumptions: dict | None = None) -> MethodResult:
    return MethodResult(method, label, False, None, assumptions or {}, {}, reason)


# --- 1. DCF (single-business) -----------------------------------------------
@dataclass
class DCFInputs:
    fcf0: float
    net_debt: float
    shares: float
    initial_growth_rate: float = 0.10
    terminal_growth_rate: float = 0.04
    wacc: float = 0.11
    projection_years: int = 5


def value_dcf(inp: DCFInputs) -> MethodResult:
    label = "DCF"
    assumptions = asdict(inp)
    if inp.fcf0 is None or inp.fcf0 <= 0:
        return _na("dcf", label, "DCF requires positive, projectable free cash flow", assumptions)
    if inp.wacc <= inp.terminal_growth_rate:
        return _na("dcf", label, "WACC must exceed terminal growth rate", assumptions)
    if not inp.shares or inp.shares <= 0:
        return _na("dcf", label, "no usable diluted share count", assumptions)

    scen = run_dcf_scenarios(
        DCFAssumptions(
            fcf0=inp.fcf0,
            initial_growth_rate=inp.initial_growth_rate,
            terminal_growth_rate=inp.terminal_growth_rate,
            wacc=inp.wacc,
            projection_years=inp.projection_years,
            net_debt=inp.net_debt,
            shares_outstanding=inp.shares,
        )
    )
    per_share = ValueRange(
        bear=scen.bear.intrinsic_value_per_share,
        base=scen.base.intrinsic_value_per_share,
        bull=scen.bull.intrinsic_value_per_share,
    )
    detail = {
        "enterprise_value": scen.base.enterprise_value,
        "equity_value": scen.base.equity_value,
        "terminal_value": scen.base.terminal_value,
        "projected_fcf": scen.base.projected_fcf,
    }
    return MethodResult("dcf", label, True, per_share, assumptions, detail)


# --- 2. Peer-PE × forward EPS (profitable franchise) ------------------------
@dataclass
class PeerPEInputs:
    forward_eps: float
    peer_avg_forward_pe: float
    premium_discount: float = 0.0       # +0.10 = 10% premium to peer avg
    pe_flex: float = 0.15               # bear/base/bull flex on target PE


def value_peer_pe(inp: PeerPEInputs) -> MethodResult:
    label = "Peer-PE × fwd EPS"
    assumptions = asdict(inp)
    if inp.forward_eps is None:
        return _na("peer_pe", label, "forward EPS not supplied (user-entered estimate)", assumptions)
    if inp.peer_avg_forward_pe is None or inp.peer_avg_forward_pe <= 0:
        return _na("peer_pe", label, "no peer-average forward P/E available", assumptions)
    if inp.forward_eps <= 0:
        return _na("peer_pe", label, "forward EPS is not positive — P/E does not apply", assumptions)

    target_pe = inp.peer_avg_forward_pe * (1 + inp.premium_discount)
    base = target_pe * inp.forward_eps
    bear = target_pe * (1 - inp.pe_flex) * inp.forward_eps
    bull = target_pe * (1 + inp.pe_flex) * inp.forward_eps
    detail = {"target_pe": target_pe, "peer_avg_forward_pe": inp.peer_avg_forward_pe}
    return MethodResult("peer_pe", label, True, ValueRange(bear, base, bull), assumptions, detail)


# --- 3. SoTP (multi-segment platform) ---------------------------------------
@dataclass
class Segment:
    name: str
    metric_value: float        # e.g. segment revenue or EBITDA (INR absolute)
    metric_type: str           # "ev_sales" | "ev_ebitda" | "pe" | "pb" | "mini_dcf"
    comparable_multiple: float
    discount: float = 0.0      # +0.20 = value at a 20% discount to the comparable
    rationale: str = ""

    def ev(self, discount_override: float | None = None, multiple_scale: float = 1.0) -> float:
        d = self.discount if discount_override is None else discount_override
        return self.metric_value * (self.comparable_multiple * multiple_scale) * (1 - d)


@dataclass
class SoTPInputs:
    segments: list[Segment]
    net_debt: float
    shares: float
    discount_flex: float = 0.10     # bear adds this to each discount, bull subtracts
    multiple_flex: float = 0.10     # bull scales comparables up, bear down


def value_sotp(inp: SoTPInputs) -> MethodResult:
    label = "Sum-of-the-Parts"
    assumptions = {
        "segments": [asdict(s) for s in inp.segments],
        "net_debt": inp.net_debt,
        "shares": inp.shares,
        "discount_flex": inp.discount_flex,
        "multiple_flex": inp.multiple_flex,
    }
    if not inp.segments:
        return _na("sotp", label, "no segments defined", assumptions)
    if not inp.shares or inp.shares <= 0:
        return _na("sotp", label, "no usable diluted share count", assumptions)

    def per_share(discount_delta: float, multiple_scale: float) -> float:
        total_ev = sum(s.ev(min(0.95, max(0.0, s.discount + discount_delta)), multiple_scale) for s in inp.segments)
        equity = total_ev - inp.net_debt
        return equity / inp.shares

    base = per_share(0.0, 1.0)
    bear = per_share(+inp.discount_flex, 1 - inp.multiple_flex)
    bull = per_share(-inp.discount_flex, 1 + inp.multiple_flex)

    base_total_ev = sum(s.ev() for s in inp.segments)
    seg_breakdown = [
        {"name": s.name, "ev": s.ev(), "pct_of_ev": (s.ev() / base_total_ev if base_total_ev else 0.0),
         "metric_type": s.metric_type, "comparable_multiple": s.comparable_multiple, "discount": s.discount}
        for s in inp.segments
    ]
    detail = {"total_ev": base_total_ev, "net_debt": inp.net_debt, "segments": seg_breakdown}
    return MethodResult("sotp", label, True, ValueRange(bear, base, bull), assumptions, detail)


# --- 4. EV/EBITDA on run-rate + reverse-DCF cross-check (annuity/infra) ------
@dataclass
class EVEBITDAInputs:
    run_rate_ebitda: float          # future-year EBITDA (user estimate, INR absolute)
    run_rate_year: int              # the year that EBITDA is for
    target_multiple: float          # chosen EV/EBITDA
    net_debt: float
    shares: float
    discount_back_rate: float       # rate to bring future value to today
    discount_back_years: float      # years from today to the run-rate year
    multiple_flex: float = 0.10
    # reverse-DCF cross-check inputs:
    fcf_conversion: float = 0.55    # FCF / EBITDA, steady-state
    rdcf_wacc: float = 0.11
    rdcf_growth: float = 0.04


def value_ev_ebitda(inp: EVEBITDAInputs) -> MethodResult:
    label = "EV/EBITDA (run-rate) + reverse-DCF"
    assumptions = asdict(inp)
    if inp.run_rate_ebitda is None or inp.run_rate_ebitda <= 0:
        return _na("ev_ebitda", label, "run-rate EBITDA not supplied or non-positive", assumptions)
    if not inp.shares or inp.shares <= 0:
        return _na("ev_ebitda", label, "no usable diluted share count", assumptions)

    def today_per_share(multiple: float) -> float:
        future_ev = multiple * inp.run_rate_ebitda
        future_equity = future_ev - inp.net_debt
        today_equity = future_equity / (1 + inp.discount_back_rate) ** inp.discount_back_years
        return today_equity / inp.shares

    base = today_per_share(inp.target_multiple)
    bear = today_per_share(inp.target_multiple * (1 - inp.multiple_flex))
    bull = today_per_share(inp.target_multiple * (1 + inp.multiple_flex))

    # Reverse-DCF cross-check: the EV/EBITDA a perpetuity-growth DCF implies.
    # implied EV/EBITDA = fcf_conversion × (1+g) / (WACC − g)
    if inp.rdcf_wacc > inp.rdcf_growth:
        implied_multiple = inp.fcf_conversion * (1 + inp.rdcf_growth) / (inp.rdcf_wacc - inp.rdcf_growth)
    else:
        implied_multiple = None
    gap = (inp.target_multiple - implied_multiple) if implied_multiple is not None else None
    detail = {
        "future_ev_base": inp.target_multiple * inp.run_rate_ebitda,
        "discount_back_rate": inp.discount_back_rate,
        "discount_back_years": inp.discount_back_years,
        "reverse_dcf_implied_multiple": implied_multiple,
        "target_vs_implied_gap": gap,
        "gap_note": _ev_gap_note(gap),
    }
    return MethodResult("ev_ebitda", label, True, ValueRange(bear, base, bull), assumptions, detail)


def _ev_gap_note(gap: float | None) -> str:
    if gap is None:
        return "reverse-DCF undefined (WACC ≤ growth)"
    if gap > 0.5:
        return "chosen multiple is richer than a DCF implies — pricing in un-contracted growth or re-rating"
    if gap < -0.5:
        return "chosen multiple is below what a DCF implies — conservative, or DCF assumptions too optimistic"
    return "chosen multiple is broadly consistent with the reverse-DCF"


# --- EV/Sales (loss-maker cross-check) --------------------------------------
@dataclass
class EVSalesInputs:
    revenue: float
    ev_sales_multiple: float
    net_debt: float
    shares: float
    multiple_flex: float = 0.15


def value_ev_sales(inp: EVSalesInputs) -> MethodResult:
    label = "EV/Sales"
    assumptions = asdict(inp)
    if inp.revenue is None or inp.revenue <= 0:
        return _na("ev_sales", label, "revenue not available", assumptions)
    if inp.ev_sales_multiple is None or inp.ev_sales_multiple <= 0:
        return _na("ev_sales", label, "EV/Sales multiple not supplied", assumptions)
    if not inp.shares or inp.shares <= 0:
        return _na("ev_sales", label, "no usable diluted share count", assumptions)

    def per_share(mult: float) -> float:
        return (inp.revenue * mult - inp.net_debt) / inp.shares

    base = per_share(inp.ev_sales_multiple)
    bear = per_share(inp.ev_sales_multiple * (1 - inp.multiple_flex))
    bull = per_share(inp.ev_sales_multiple * (1 + inp.multiple_flex))
    return MethodResult("ev_sales", label, True, ValueRange(bear, base, bull), assumptions, {})


# --- Dividend-discount (bank cross-check) -----------------------------------
@dataclass
class DDMInputs:
    dividend_per_share: float
    growth: float
    cost_of_equity: float
    flex: float = 0.10


def value_ddm(inp: DDMInputs) -> MethodResult:
    label = "Dividend discount"
    assumptions = asdict(inp)
    if inp.dividend_per_share is None or inp.dividend_per_share <= 0:
        return _na("ddm", label, "no dividend to discount", assumptions)
    if inp.cost_of_equity is None or inp.cost_of_equity <= inp.growth:
        return _na("ddm", label, "cost of equity must exceed dividend growth", assumptions)

    def value(coe: float) -> float:
        return inp.dividend_per_share * (1 + inp.growth) / (coe - inp.growth)

    base = value(inp.cost_of_equity)
    bear = value(inp.cost_of_equity * (1 + inp.flex))   # higher CoE -> lower value
    bull = value(inp.cost_of_equity * (1 - inp.flex))
    return MethodResult("ddm", label, True, ValueRange(bear, base, bull), assumptions, {})


# --- 5. P/B × sustainable RoE (bank / financial) ----------------------------
@dataclass
class PBRoEInputs:
    book_value_per_share: float
    sustainable_roe: float          # e.g. 0.16
    cost_of_equity: float           # e.g. 0.13
    growth: float = 0.05            # sustainable growth in book value
    pb_flex: float = 0.15


def value_pb_roe(inp: PBRoEInputs) -> MethodResult:
    label = "P/B × sustainable RoE"
    assumptions = asdict(inp)
    if inp.book_value_per_share is None or inp.book_value_per_share <= 0:
        return _na("pb_roe", label, "book value per share not available", assumptions)
    if inp.sustainable_roe is None or inp.cost_of_equity is None:
        return _na("pb_roe", label, "RoE and cost of equity required", assumptions)
    if inp.cost_of_equity <= inp.growth:
        return _na("pb_roe", label, "cost of equity must exceed growth for a finite justified P/B", assumptions)

    # Excess-return justified P/B = (RoE − g) / (CoE − g)
    justified_pb = (inp.sustainable_roe - inp.growth) / (inp.cost_of_equity - inp.growth)
    base = inp.book_value_per_share * justified_pb
    bear = inp.book_value_per_share * justified_pb * (1 - inp.pb_flex)
    bull = inp.book_value_per_share * justified_pb * (1 + inp.pb_flex)
    detail = {"justified_pb": justified_pb}
    return MethodResult("pb_roe", label, True, ValueRange(bear, base, bull), assumptions, detail)
