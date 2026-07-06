"""Assemble the valuation workbench (ORVE roadmap §6).

Takes a canonical CompanyDataset + a (possibly empty) user assumption set,
routes to an archetype, builds each method's inputs from the data with sane
defaults, applies user overrides, computes the primary method and its
cross-check, and adds margin-of-safety and a sensitivity tornado. All numbers
come from the deterministic engine; nothing here is guessed.
"""

from __future__ import annotations

from app.data.coverage import coverage_report
from app.data.dataset import CompanyDataset, net_debt_of
from app.valuation.methods import (
    DCFInputs,
    DDMInputs,
    EVEBITDAInputs,
    EVSalesInputs,
    PBRoEInputs,
    PeerPEInputs,
    Segment,
    SoTPInputs,
    value_dcf,
    value_ddm,
    value_ev_ebitda,
    value_ev_sales,
    value_pb_roe,
    value_peer_pe,
    value_sotp,
)
from app.valuation.reconciliation import reconcile_segments_vs_consolidated
from app.valuation.smart_defaults import get_smart_defaults
from app.valuation.router import Archetype, route
from app.valuation.workbench import cross_check, margin_of_safety, sensitivity_tornado


def _f(datum):
    return None if datum.is_missing else datum.value


def _defaults(ds: CompanyDataset) -> dict:
    """Sane default inputs derived from the dataset. Per-method values that the
    user must supply (peer PE, forward EPS, segments) stay None → that method
    shows N/A until entered (§6.8)."""
    nd = net_debt_of(ds)
    net_debt = nd.with_leases if nd is not None else 0.0
    try:
        shares = ds.shares.for_per_share()
    except ValueError:
        shares = None

    ebitda = _f(ds.ebitda)
    revenue = _f(ds.revenue)
    market_cap = _f(ds.market_cap)
    ev = (market_cap + net_debt) if market_cap is not None else None
    cur_ev_ebitda = (ev / ebitda) if (ev is not None and ebitda) else None
    if cur_ev_ebitda is not None and (cur_ev_ebitda < 0 or cur_ev_ebitda > 200):
        cur_ev_ebitda = None
    cur_ev_sales = (ev / revenue) if (ev is not None and revenue) else None

    return {
        "net_debt": net_debt,
        "shares": shares,
        "fcf0": _f(ds.fcf),
        "ebitda": ebitda,
        "revenue": revenue,
        "eps": _f(ds.trailing_eps),
        "bvps": _f(ds.book_value_per_share),
        "roe": _f(ds.return_on_equity),
        "dividend": _f(ds.dividend_per_share),
        "cur_ev_ebitda": cur_ev_ebitda,
        "cur_ev_sales": cur_ev_sales,
        "sector": ds.sector,
        "industry": ds.industry,
    }


def _dcf_inputs(d: dict, ov: dict) -> DCFInputs:
    return DCFInputs(
        fcf0=ov.get("fcf0", d["fcf0"]) or 0.0,
        net_debt=ov.get("net_debt", d["net_debt"]),
        shares=ov.get("shares", d["shares"]) or 0.0,
        initial_growth_rate=ov.get("initial_growth_rate", 0.10),
        terminal_growth_rate=ov.get("terminal_growth_rate", ov.get("terminal_growth", 0.04)),
        wacc=ov.get("wacc", 0.11),
        projection_years=ov.get("projection_years", 5),
    )


# Keys that, if the user has supplied any, mean the EV/EBITDA assumptions are no
# longer placeholder defaults.
_EV_EBITDA_USER_KEYS = ("run_rate_ebitda", "run_rate_year", "target_multiple",
                        "discount_back_rate", "discount_back_years", "run_rate_growth")

# A run-rate normalises over ~3 years by convention — short enough to be credible,
# long enough that the discount actually bites.
_EV_EBITDA_HORIZON_YEARS = 3


def _ev_ebitda_inputs(d: dict, ov: dict) -> EVEBITDAInputs:
    # Seed a real forward view instead of echoing today's price back: grow current
    # EBITDA at the sector-calibrated rate over a short horizon, then discount at the
    # sector WACC. Without this the defaults (today's EBITDA × today's multiple,
    # discounted 0 years) trivially reconstruct the market price → 0% margin of safety
    # and a discount-rate sensitivity of exactly zero.
    sd = get_smart_defaults(d.get("sector"), d.get("industry"))
    horizon = ov.get("discount_back_years", _EV_EBITDA_HORIZON_YEARS)
    growth = ov.get("run_rate_growth", sd.get("initial_growth_rate", 0.10))
    base_ebitda = d["ebitda"]
    default_run_rate = base_ebitda * (1 + growth) ** horizon if base_ebitda else 0.0
    return EVEBITDAInputs(
        run_rate_ebitda=ov.get("run_rate_ebitda", default_run_rate) or 0.0,
        run_rate_year=ov.get("run_rate_year", horizon),
        target_multiple=ov.get("target_multiple", d["cur_ev_ebitda"] or 10.0),
        net_debt=ov.get("net_debt", d["net_debt"]),
        shares=ov.get("shares", d["shares"]) or 0.0,
        discount_back_rate=ov.get("discount_back_rate", sd.get("wacc", 0.12)),
        discount_back_years=ov.get("discount_back_years", horizon),
        multiple_flex=ov.get("multiple_flex", 0.10),
        fcf_conversion=ov.get("fcf_conversion", 0.55),
        rdcf_wacc=ov.get("rdcf_wacc", 0.11),
        rdcf_growth=ov.get("rdcf_growth", 0.04),
    )


def _ev_sales_inputs(d: dict, ov: dict) -> EVSalesInputs:
    return EVSalesInputs(
        revenue=ov.get("revenue", d["revenue"]) or 0.0,
        ev_sales_multiple=ov.get("ev_sales_multiple", d["cur_ev_sales"] or 2.0),
        net_debt=ov.get("net_debt", d["net_debt"]),
        shares=ov.get("shares", d["shares"]) or 0.0,
    )


def _peer_pe_inputs(d: dict, ov: dict) -> PeerPEInputs:
    return PeerPEInputs(
        forward_eps=ov.get("forward_eps", d["eps"]),  # trailing EPS as a placeholder until user enters forward
        peer_avg_forward_pe=ov.get("peer_avg_forward_pe"),  # user-entered; None -> N/A
        premium_discount=ov.get("premium_discount", 0.0),
    )


def _pb_roe_inputs(d: dict, ov: dict) -> PBRoEInputs:
    return PBRoEInputs(
        book_value_per_share=ov.get("book_value_per_share", d["bvps"]),
        sustainable_roe=ov.get("sustainable_roe", d["roe"]),
        cost_of_equity=ov.get("cost_of_equity", 0.13),
        growth=ov.get("growth", 0.05),
    )


def _ddm_inputs(d: dict, ov: dict) -> DDMInputs:
    return DDMInputs(
        dividend_per_share=ov.get("dividend_per_share", d["dividend"]),
        growth=ov.get("growth", 0.05),
        cost_of_equity=ov.get("cost_of_equity", 0.13),
    )


def _sotp_inputs(d: dict, ov: dict) -> SoTPInputs:
    seg_raw = ov.get("segments")
    if seg_raw:
        segments = [
            Segment(
                name=s.get("name", "Segment"),
                metric_value=s.get("metric_value", 0.0),
                metric_type=s.get("metric_type", "ev_ebitda"),
                comparable_multiple=s.get("comparable_multiple", 0.0),
                discount=s.get("discount", 0.0),
                rationale=s.get("rationale", ""),
            )
            for s in seg_raw
        ]
    else:
        # single-business collapse: one segment on whole-company EBITDA
        segments = [Segment("Whole business", d["ebitda"] or 0.0, "ev_ebitda", d["cur_ev_ebitda"] or 10.0)]
    return SoTPInputs(
        segments=segments,
        net_debt=ov.get("net_debt", d["net_debt"]),
        shares=ov.get("shares", d["shares"]) or 0.0,
    )


def _compute(method: str, d: dict, ov: dict):
    if method == "dcf":
        return value_dcf(_dcf_inputs(d, ov)), _dcf_inputs(d, ov)
    if method == "ev_ebitda" or method == "reverse_dcf":
        return value_ev_ebitda(_ev_ebitda_inputs(d, ov)), _ev_ebitda_inputs(d, ov)
    if method == "ev_sales":
        return value_ev_sales(_ev_sales_inputs(d, ov)), _ev_sales_inputs(d, ov)
    if method == "peer_pe":
        return value_peer_pe(_peer_pe_inputs(d, ov)), _peer_pe_inputs(d, ov)
    if method == "pb_roe":
        return value_pb_roe(_pb_roe_inputs(d, ov)), _pb_roe_inputs(d, ov)
    if method == "ddm":
        return value_ddm(_ddm_inputs(d, ov)), _ddm_inputs(d, ov)
    if method == "sotp" or method == "blended_pe_sanity":
        return value_sotp(_sotp_inputs(d, ov)), _sotp_inputs(d, ov)
    raise ValueError(f"unknown method {method}")


def _sensitivity(method: str, inputs) -> dict | None:
    """Tornado for the primary method: which assumption moves the base value
    most. Returns None for methods without a natural numeric sweep."""
    def base_of(fn, inp):
        r = fn(inp)
        return r.per_share.base if (r.applicable and r.per_share) else None

    if method == "dcf":
        return sensitivity_tornado(inputs, lambda i: base_of(value_dcf, i),
                                   [("wacc", inputs.wacc - 0.01, inputs.wacc + 0.01),
                                    ("terminal_growth_rate", inputs.terminal_growth_rate - 0.01, inputs.terminal_growth_rate + 0.01),
                                    ("initial_growth_rate", max(0.0, inputs.initial_growth_rate - 0.03), inputs.initial_growth_rate + 0.03)])
    if method in ("ev_ebitda", "reverse_dcf"):
        return sensitivity_tornado(inputs, lambda i: base_of(value_ev_ebitda, i),
                                   [("target_multiple", inputs.target_multiple * 0.9, inputs.target_multiple * 1.1),
                                    ("discount_back_rate", inputs.discount_back_rate - 0.02, inputs.discount_back_rate + 0.02)])
    if method == "pb_roe":
        roe = inputs.sustainable_roe or 0.15
        return sensitivity_tornado(inputs, lambda i: base_of(value_pb_roe, i),
                                   [("sustainable_roe", max(0.01, roe - 0.02), roe + 0.02),
                                    ("cost_of_equity", inputs.cost_of_equity - 0.01, inputs.cost_of_equity + 0.01)])
    if method == "peer_pe":
        return sensitivity_tornado(inputs, lambda i: base_of(value_peer_pe, i),
                                   [("peer_avg_forward_pe", (inputs.peer_avg_forward_pe or 0) * 0.9, (inputs.peer_avg_forward_pe or 0) * 1.1),
                                    ("premium_discount", inputs.premium_discount - 0.1, inputs.premium_discount + 0.1)])
    if method == "sotp":
        return sensitivity_tornado(inputs, lambda i: base_of(value_sotp, i),
                                   [("discount_flex", 0.05, 0.20), ("multiple_flex", 0.05, 0.20)])
    return None


def _implied_expectations(method: str, inputs, d: dict, current_price: float | None) -> dict | None:
    """What EBITDA growth rate is the market pricing in at the current price?
    Only meaningful for EV/EBITDA (the primary method for most Indian largecaps).
    Solves: price = (ebitda*(1+g)^horizon * multiple - net_debt) / shares / (1+wacc)^horizon for g.
    """
    if method not in ("ev_ebitda", "reverse_dcf"):
        return None
    if not current_price or current_price <= 0:
        return None
    try:
        from dataclasses import replace as dc_replace
        base_ebitda = d.get("ebitda")
        if not base_ebitda or base_ebitda <= 0:
            return None
        multiple = inputs.target_multiple
        net_debt = inputs.net_debt
        shares = inputs.shares
        wacc = inputs.discount_back_rate
        horizon = inputs.discount_back_years
        if not shares or shares <= 0 or not multiple or multiple <= 0:
            return None

        # Binary search: find g such that today_per_share(g) == current_price
        def today_price(g: float) -> float:
            run_rate = base_ebitda * (1 + g) ** horizon
            future_ev = multiple * run_rate
            future_equity = future_ev - net_debt
            today_equity = future_equity / (1 + wacc) ** horizon
            return today_equity / shares

        lo, hi = -0.30, 0.60
        if today_price(lo) > current_price or today_price(hi) < current_price:
            return None  # price outside solvable range

        for _ in range(60):
            mid = (lo + hi) / 2
            if today_price(mid) < current_price:
                lo = mid
            else:
                hi = mid
        implied_g = (lo + hi) / 2

        # Historical EBITDA CAGR from dataset trends if available
        hist_cagr = None
        try:
            trends = d.get("ebitda_trend") or []
            if len(trends) >= 2:
                v0, vn = trends[0], trends[-1]
                n = len(trends) - 1
                if v0 and vn and v0 > 0 and vn > 0:
                    hist_cagr = (vn / v0) ** (1 / n) - 1
        except Exception:
            pass

        vs_historical = None
        if hist_cagr is not None:
            vs_historical = round((implied_g - hist_cagr) * 100, 1)

        label = (
            "Market is pricing in more growth than historical — priced for optimism"
            if (vs_historical is not None and vs_historical > 3)
            else "Market is pricing in less growth than historical — potential undervaluation"
            if (vs_historical is not None and vs_historical < -3)
            else "Market-implied growth is broadly in line with historical"
        )

        return {
            "implied_growth_rate": round(implied_g * 100, 1),
            "horizon_years": horizon,
            "historical_cagr": round(hist_cagr * 100, 1) if hist_cagr is not None else None,
            "vs_historical_pct": vs_historical,
            "label": label,
            "method": method,
        }
    except Exception:
        return None


def build_workbench(ds: CompanyDataset, assumptions: dict | None = None) -> dict:
    assumptions = assumptions or {}
    d = _defaults(ds)
    override_archetype = assumptions.get("archetype")
    n_segments = len(assumptions.get("sotp", {}).get("segments", []) or [])

    decision = route(
        ds.sector, ds.industry, ds.is_loss_maker, n_segments=max(1, n_segments),
        override=Archetype(override_archetype) if override_archetype else None,
        ticker=getattr(ds, "ticker", None),
    )

    primary_name = decision.primary_method
    cross_name = decision.cross_check_method

    primary_ov = assumptions.get(primary_name, {})
    primary_result, primary_inputs = _compute(primary_name, d, primary_ov)

    # Flag when an EV/EBITDA valuation is running on estimated defaults (user hasn't
    # entered a forward run-rate / multiple) so the UI can say so rather than present
    # the seeded number as a firm view.
    assumptions_placeholder = (
        primary_name in ("ev_ebitda", "reverse_dcf")
        and not any(k in primary_ov for k in _EV_EBITDA_USER_KEYS)
    )

    # The reverse-DCF cross-check is not a second per-share method — it is the
    # EV/EBITDA a DCF *implies*, compared to the chosen multiple (it lives in the
    # primary EV/EBITDA result's detail). Surface that gap rather than recomputing
    # the same method and trivially "agreeing" (§2.5).
    if cross_name == "reverse_dcf":
        det = primary_result.detail if primary_result.applicable else {}
        cross_result = None
        comparison = {
            "status": "multiple_check",
            "kind": "reverse_dcf",
            "chosen_multiple": (primary_result.assumptions or {}).get("target_multiple"),
            "implied_multiple": det.get("reverse_dcf_implied_multiple"),
            "gap": det.get("target_vs_implied_gap"),
            "note": det.get("gap_note", "reverse-DCF cross-check"),
        }
    else:
        cross_result, _ = _compute(cross_name, d, assumptions.get(cross_name, {}))
        comparison = cross_check(primary_result, cross_result)
    price = _f(ds.price) or 0.0
    mos = (
        margin_of_safety(price, primary_result.per_share.base)
        if (primary_result.applicable and primary_result.per_share and price)
        else None
    )
    sensitivity = _sensitivity(primary_name, primary_inputs) if primary_result.applicable else None

    # Segment-sum-vs-consolidated reconciliation (Phase 3 §2.2): only applies
    # when SoTP is in play and the inputs have segments. Surfaced alongside the
    # ingest-time checks, never silently dropped; a break lowers confidence.
    extra_reconciliations = []
    confidence = ds.confidence
    if primary_name == "sotp" and isinstance(primary_inputs, SoTPInputs):
        seg_check = reconcile_segments_vs_consolidated(
            primary_inputs.segments, {"revenue": d["revenue"], "ebitda": d["ebitda"]}
        )
        if seg_check is not None:
            extra_reconciliations.append(seg_check)
            if not seg_check.passed:
                confidence = max(0.0, confidence - 20.0)

    implied = _implied_expectations(primary_name, primary_inputs, d, _f(ds.price))

    return {
        "ticker": ds.ticker,
        "company_name": ds.company_name,
        "currency": ds.price_currency,
        "current_price": _f(ds.price),
        "confidence": confidence,
        "coverage": coverage_report(ds).to_dict(),
        "router": decision.to_dict(),
        "net_debt": {"with_leases": d["net_debt"]},
        "primary": primary_result.to_dict(),
        "cross_check": cross_result.to_dict() if cross_result is not None else None,
        "cross_check_comparison": comparison,
        "margin_of_safety": mos,
        "assumptions_placeholder": assumptions_placeholder,
        "sensitivity": sensitivity,
        "implied_expectations": implied,
        "reconciliations": [r.to_dict() for r in extra_reconciliations],
        "dataset": ds.to_dict(),
    }
