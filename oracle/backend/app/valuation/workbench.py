"""Shared valuation mechanics (ORVE roadmap §3.4 / §6.4).

Cross-check (never single-source a valuation), the sensitivity tornado (which
assumption actually moves the answer), margin of safety, and the reproducibility
snapshot. All deterministic Python.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Callable

from app.valuation.methods import MethodResult, ValueRange

CODE_VERSION = "orve-phase2-0.1"


# --- Cross-check (§2.5 / §3.4) ----------------------------------------------
def cross_check(primary: MethodResult, cross: MethodResult, tolerance_pct: float = 15.0) -> dict:
    """Compare two methods' base values. ORVE never shows a lone number: the
    two either agree (within tolerance) or the UI states why they diverge."""
    if not primary.applicable or primary.per_share is None:
        return {"status": "primary_na", "note": f"primary method N/A: {primary.na_reason}"}
    if not cross.applicable or cross.per_share is None:
        return {
            "status": "cross_na",
            "note": f"cross-check ({cross.label}) is N/A: {cross.na_reason}. Showing primary alone with this caveat.",
            "primary_base": primary.per_share.base,
        }
    p, c = primary.per_share.base, cross.per_share.base
    scale = max(abs(p), abs(c), 1e-9)
    gap_pct = (p - c) / scale * 100
    agree = abs(gap_pct) <= tolerance_pct
    return {
        "status": "agree" if agree else "diverge",
        "primary_base": p,
        "cross_base": c,
        "gap_pct": gap_pct,
        "note": (
            f"{primary.label} and {cross.label} agree within {tolerance_pct:.0f}%."
            if agree
            else f"{primary.label} is {gap_pct:+.0f}% vs {cross.label} — the methods disagree; "
            f"reconcile which assumption drives the gap before trusting either."
        ),
    }


# --- Margin of safety (§3.4) ------------------------------------------------
def margin_of_safety(current_price: float, base_value: float, threshold_pct: float = 40.0) -> dict:
    """Discount of current price to base value, as a % of base value (discount_pct).
    Also returns upside_pct = (base_value - current_price) / current_price * 100,
    which is the conventional Graham/Buffett 'margin of safety' denominator.
    The UI displays both, clearly labelled. Flag when discount_pct clears the threshold."""
    if base_value <= 0:
        return {"discount_pct": None, "upside_pct": None, "flagged": False, "note": "base value not positive"}
    discount_pct = (base_value - current_price) / base_value * 100
    upside_pct = (base_value - current_price) / current_price * 100 if current_price > 0 else None
    if abs(discount_pct) < 0.05:  # kill negative-zero display ("-0.0%")
        discount_pct = 0.0
    if upside_pct is not None and abs(upside_pct) < 0.05:
        upside_pct = 0.0
    return {
        "discount_pct": discount_pct,
        "upside_pct": upside_pct,
        "flagged": discount_pct >= threshold_pct,
        "threshold_pct": threshold_pct,
        "note": (
            f"price is {discount_pct:.0f}% below fair value — clears the {threshold_pct:.0f}% discount-to-fair-value bar"
            if discount_pct >= threshold_pct
            else f"price is {discount_pct:.0f}% {'below' if discount_pct >= 0 else 'above'} fair value"
        ),
    }


# --- Sensitivity tornado (§3.4) ---------------------------------------------
def sensitivity_tornado(base_inputs, value_fn: Callable, perturbations: list[tuple]) -> dict:
    """For the chosen method, show how the base per-share output moves when each
    assumption is flexed low/high — sorted by swing, biggest mover first.

    base_inputs: the method's input dataclass.
    value_fn: maps an input dataclass to its base per-share value, or None if N/A.
    perturbations: list of (field_name, low_value, high_value).
    """
    base = value_fn(base_inputs)
    rows = []
    for field_name, low, high in perturbations:
        lo_v = value_fn(replace(base_inputs, **{field_name: low}))
        hi_v = value_fn(replace(base_inputs, **{field_name: high}))
        if lo_v is None or hi_v is None:
            continue
        a, b = sorted((lo_v, hi_v))
        rows.append({
            "param": field_name,
            "low_output": a,
            "high_output": b,
            "swing": b - a,
            "low_input": low,
            "high_input": high,
        })
    rows.sort(key=lambda r: r["swing"], reverse=True)
    return {"base": base, "rows": rows}


# --- Reproducibility snapshot (§2.8) ----------------------------------------
def reproducibility_snapshot(ticker: str, dataset_dict: dict, router_dict: dict, assumptions: dict, created_at_iso: str) -> dict:
    """Bundle everything needed to reproduce a dossier exactly: the input data
    with its as_of dates, the routing decision, the full assumption set, and the
    code version. Same bundle in → same numbers out, always."""
    return {
        "ticker": ticker,
        "created_at": created_at_iso,
        "code_version": CODE_VERSION,
        "dataset": dataset_dict,
        "router": router_dict,
        "assumptions": assumptions,
    }


def range_to_dict(r: ValueRange | None) -> dict | None:
    return r.to_dict() if r else None
