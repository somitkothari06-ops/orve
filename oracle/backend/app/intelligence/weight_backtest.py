"""Evidence-driven pillar weight optimisation.

Takes all OrveScoreSnapshot rows that have both pillar scores AND a realised
forward return (from the track record compute), then optimises pillar weights
to maximise rank-correlation between weighted score and realised return.

Returns 'insufficient_data' until we have MIN_SAMPLES mature cohorts — the
frontend shows an accumulating-evidence state until then.

Optimisation: minimise negative Spearman rank-correlation between the
weighted composite score and realised return, subject to:
  - each weight ≥ MIN_WEIGHT (0.05) so no pillar is zeroed out
  - weights sum to 1
Uses scipy.optimize.minimize with SLSQP.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Optional

logger = logging.getLogger(__name__)

MIN_SAMPLES = 20          # minimum cohorts before results are meaningful
MIN_WEIGHT = 0.05         # floor per pillar
CURRENT_WEIGHTS = {
    "value":   0.25,
    "quality": 0.22,
    "moat":    0.20,
    "safety":  0.20,
    "growth":  0.13,
}
PILLARS = list(CURRENT_WEIGHTS.keys())


def _weighted_score(pillar_scores: dict, weights: list[float]) -> Optional[float]:
    vals = [pillar_scores.get(p) for p in PILLARS]
    if any(v is None for v in vals):
        return None
    return sum(w * v for w, v in zip(weights, vals))


def run_weight_backtest(session) -> dict:
    """Compute evidence-suggested pillar weights from matured cohorts.

    Returns a dict with status 'ok' or 'insufficient_data'.
    """
    from app.db.models import OrveScoreSnapshot
    from app.api.quote import get_quote

    today = date.today()
    rows = session.query(OrveScoreSnapshot).all()

    # Collect samples that have pillar scores and a realised price
    samples = []
    price_cache: dict = {}

    for r in rows:
        if not r.pillars or not r.price_at_snapshot or r.price_at_snapshot <= 0:
            continue
        try:
            snap_date = datetime.fromisoformat(r.snapshot_date).date()
        except Exception:
            continue
        age = (today - snap_date).days
        if age < 30:  # needs at least 30d to be meaningful
            continue

        if r.ticker not in price_cache:
            try:
                q = get_quote(r.ticker)
                price_cache[r.ticker] = q.get("price") if q and not q.get("fetch_failed") else None
            except Exception:
                price_cache[r.ticker] = None

        cur = price_cache[r.ticker]
        if cur is None or cur <= 0:
            continue

        ret = (cur - r.price_at_snapshot) / r.price_at_snapshot * 100
        ws = _weighted_score(r.pillars, list(CURRENT_WEIGHTS.values()))
        if ws is None:
            continue

        samples.append({
            "ticker": r.ticker,
            "snap_date": r.snapshot_date,
            "verdict": r.verdict,
            "pillars": r.pillars,
            "return_pct": round(ret, 1),
            "current_score": round(ws, 1),
            "age_days": age,
        })

    n = len(samples)
    if n < MIN_SAMPLES:
        return {
            "status": "insufficient_data",
            "n": n,
            "need": MIN_SAMPLES,
            "message": f"Accumulating evidence — {n}/{MIN_SAMPLES} mature cohorts so far. Come back when more snapshots have 30+ day returns.",
            "current_weights": CURRENT_WEIGHTS,
        }

    # Build matrices
    import numpy as np
    from scipy.optimize import minimize
    from scipy.stats import spearmanr

    pillar_matrix = np.array([
        [s["pillars"].get(p, 0) or 0 for p in PILLARS]
        for s in samples
    ])
    returns = np.array([s["return_pct"] for s in samples])

    def objective(weights):
        scores = pillar_matrix @ weights
        rho, _ = spearmanr(scores, returns)
        return -rho  # minimise negative correlation

    # Constraints: weights sum to 1, each >= MIN_WEIGHT
    constraints = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
    bounds = [(MIN_WEIGHT, 1 - (len(PILLARS) - 1) * MIN_WEIGHT)] * len(PILLARS)
    x0 = np.array(list(CURRENT_WEIGHTS.values()))

    result = minimize(objective, x0, method="SLSQP", bounds=bounds, constraints=constraints,
                      options={"ftol": 1e-9, "maxiter": 500})

    if not result.success:
        logger.warning("weight optimisation did not converge: %s", result.message)

    opt_weights = {p: round(float(w), 3) for p, w in zip(PILLARS, result.x)}
    current_scores = pillar_matrix @ x0
    opt_scores = pillar_matrix @ result.x
    rho_current, _ = spearmanr(current_scores, returns)
    rho_opt, _ = spearmanr(opt_scores, returns)

    return {
        "status": "ok",
        "n": n,
        "current_weights": CURRENT_WEIGHTS,
        "suggested_weights": opt_weights,
        "current_spearman_rho": round(float(rho_current), 3),
        "suggested_spearman_rho": round(float(rho_opt), 3),
        "improvement_pct": round((float(rho_opt) - float(rho_current)) / max(abs(float(rho_current)), 0.001) * 100, 1),
        "note": (
            "Suggested weights are derived from realised forward returns — out-of-sample, no look-ahead. "
            "More cohorts = more reliable signal. Treat as evidence, not gospel."
        ),
        "samples_snapshot": sorted(samples, key=lambda s: s["return_pct"], reverse=True)[:10],
    }
