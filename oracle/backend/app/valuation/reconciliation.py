"""SoTP-specific reconciliation (ORVE roadmap Phase 3 §2.2): segment figures
must sum to the consolidated number they're meant to be a slice of.

Only checked when every segment uses the SAME underlying metric (all revenue,
or all EBITDA) — mixing an EV/Sales segment with an EV/EBITDA segment means
there is no single consolidated figure to sum against, so the check correctly
declines to run rather than comparing apples to oranges (honest abstention,
not a faked pass).
"""

from __future__ import annotations

from app.data.canonical import ReconciliationCheck, reconcile

_METRIC_TO_CONSOLIDATED = {
    "ev_sales": "revenue",
    "ev_ebitda": "ebitda",
}


def reconcile_segments_vs_consolidated(segments: list, consolidated: dict) -> ReconciliationCheck | None:
    """`segments` are valuation.methods.Segment instances; `consolidated` maps
    {"revenue": float|None, "ebitda": float|None}. Returns None when the check
    doesn't apply (mixed metric types, or no consolidated figure to compare)."""
    if not segments:
        return None
    metric_types = {s.metric_type for s in segments}
    if len(metric_types) != 1:
        return None
    metric_type = metric_types.pop()
    consolidated_field = _METRIC_TO_CONSOLIDATED.get(metric_type)
    if consolidated_field is None:
        return None
    consolidated_value = consolidated.get(consolidated_field)
    if consolidated_value is None:
        return None

    segment_sum = sum(s.metric_value for s in segments)
    return reconcile(f"segment {consolidated_field} sum vs consolidated", segment_sum, consolidated_value, tolerance_pct=5.0)
