"""Reconciliation-engine tests (Phase 3 §2.2): segment sums vs consolidated,
and the orchestrator-level confidence drop on a planted mismatch."""

import math

from app.valuation.methods import Segment
from app.valuation.reconciliation import reconcile_segments_vs_consolidated


def test_segments_tie_to_consolidated_ebitda():
    segs = [
        Segment("A", metric_value=600.0, metric_type="ev_ebitda", comparable_multiple=10.0),
        Segment("B", metric_value=400.0, metric_type="ev_ebitda", comparable_multiple=8.0),
    ]
    check = reconcile_segments_vs_consolidated(segs, {"revenue": None, "ebitda": 1000.0})
    assert check is not None
    assert check.passed


def test_planted_mismatch_is_caught():
    segs = [
        Segment("A", metric_value=600.0, metric_type="ev_ebitda", comparable_multiple=10.0),
        Segment("B", metric_value=400.0, metric_type="ev_ebitda", comparable_multiple=8.0),
    ]
    # consolidated EBITDA says 1500, segments only sum to 1000 — a real mismatch
    check = reconcile_segments_vs_consolidated(segs, {"revenue": None, "ebitda": 1500.0})
    assert check is not None
    assert not check.passed
    assert "off by" in check.note


def test_mixed_metric_types_decline_to_check():
    segs = [
        Segment("A", metric_value=600.0, metric_type="ev_ebitda", comparable_multiple=10.0),
        Segment("B", metric_value=400.0, metric_type="ev_sales", comparable_multiple=4.0),
    ]
    # no single consolidated figure both segments are slices of -> honest abstention
    check = reconcile_segments_vs_consolidated(segs, {"revenue": 2000.0, "ebitda": 1000.0})
    assert check is None


def test_revenue_basis_used_for_ev_sales_segments():
    segs = [
        Segment("A", metric_value=1200.0, metric_type="ev_sales", comparable_multiple=3.0),
        Segment("B", metric_value=800.0, metric_type="ev_sales", comparable_multiple=2.0),
    ]
    check = reconcile_segments_vs_consolidated(segs, {"revenue": 2000.0, "ebitda": None})
    assert check is not None and check.passed


def test_no_consolidated_figure_declines_to_check():
    segs = [Segment("A", metric_value=600.0, metric_type="ev_ebitda", comparable_multiple=10.0)]
    check = reconcile_segments_vs_consolidated(segs, {"revenue": None, "ebitda": None})
    assert check is None


def test_empty_segments_declines_to_check():
    assert reconcile_segments_vs_consolidated([], {"revenue": 1000.0, "ebitda": 500.0}) is None
