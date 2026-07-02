"""VEDA batch analysis engine (§9): loop ORACLE's proven analysis over many
stocks, rank them, aggregate by sector, and surface catalysts.

Key design decisions:
  - Uses the exact same _run_analysis logic as ORACLE — no new valuation code.
  - Analysis is synchronous and sequential; for a large universe the caller
    should run this as a background task and poll for completion.
  - Results are cached in VedaRankingSnapshot so the ranking table loads
    instantly after the first analysis run.
  - A failed single stock never fails the batch — the error is stored in the
    snapshot and the stock shows in the ranking with an error flag.
  - No LLM calls per stock (the ORACLE routes already handle that on demand).
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.api.routes import _run_analysis  # Reuse ORACLE's analysis pipeline
from app.api.schemas import WeightsInput
from app.db.models import VedaRankingSnapshot, VedaUniverseStock, ValuationSettings
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


def _load_saved_weights(ticker: str) -> WeightsInput:
    """Load per-ticker saved weights from DB; fall back to defaults."""
    db = SessionLocal()
    try:
        row = db.get(ValuationSettings, ticker)
        if row:
            return WeightsInput(
                dcf_weight=row.dcf_weight,
                multiples_weight=row.multiples_weight,
                initial_growth_rate=row.initial_growth_rate,
                terminal_growth_rate=row.terminal_growth_rate,
                wacc=row.wacc,
                projection_years=row.projection_years,
            )
    except Exception:
        pass
    finally:
        db.close()
    return WeightsInput()


def analyze_one(ticker: str, run_id: str) -> dict:
    """Run ORACLE's analysis on a single ticker and return the ranking fields.
    Uses per-ticker saved weights if the user has tuned them; otherwise defaults.
    Never raises — returns an error dict on failure."""
    try:
        weights = _load_saved_weights(ticker)
        analysis = _run_analysis(ticker, weights)
        b = analysis["blended"]
        cone = analysis.get("volatility_cone", {})
        signals = analysis.get("signals", [])
        return {
            "ticker": ticker,
            "company_name": analysis.get("company_name", ticker),
            "sector": analysis.get("fundamentals", {}).get("sector"),
            "current_price": analysis.get("current_price"),
            "fair_value_base": b.get("base"),
            "upside_pct": b.get("upside_pct_base"),
            "margin_of_safety_pct": b.get("margin_of_safety_pct"),
            "mos_flag": b.get("margin_of_safety_flag", False),
            "archetype": analysis.get("archetype"),
            "annualized_vol": cone.get("annualized_volatility"),
            "signal_score": _signal_score(signals),
            "liquidity_reliable": analysis.get("liquidity", {}).get("reliable", True),
            "confidence": analysis.get("calibration", {}).get("has_enough_data"),
            "raw_analysis": analysis,
            "error": None,
        }
    except Exception as exc:
        logger.warning("VEDA: %s failed — %s", ticker, exc)
        return {"ticker": ticker, "error": str(exc)}


def _signal_score(signals: list) -> str:
    """Aggregate signal statuses into a single score."""
    if not signals:
        return "neutral"
    greens = sum(1 for s in signals if s.get("status") == "green")
    reds = sum(1 for s in signals if s.get("status") == "red")
    if greens > reds and greens >= len(signals) / 2:
        return "bullish"
    if reds > greens and reds >= len(signals) / 2:
        return "bearish"
    return "neutral"


def save_ranking_snapshot(session: Session, ticker: str, run_id: str, result: dict) -> VedaRankingSnapshot:
    """Upsert a ranking snapshot row. Removes any prior snapshot for this
    (ticker, run_id) to keep the unique constraint happy, then inserts."""
    existing = (
        session.query(VedaRankingSnapshot)
        .filter_by(ticker=ticker, run_id=run_id)
        .first()
    )
    if existing:
        session.delete(existing)
        session.flush()
    snap = VedaRankingSnapshot(
        ticker=ticker,
        run_id=run_id,
        analyzed_at=datetime.now(timezone.utc),
        company_name=result.get("company_name"),
        sector=result.get("sector"),
        current_price=result.get("current_price"),
        fair_value_base=result.get("fair_value_base"),
        upside_pct=result.get("upside_pct"),
        margin_of_safety_pct=result.get("margin_of_safety_pct"),
        mos_flag=result.get("mos_flag", False),
        annualized_vol=result.get("annualized_vol"),
        archetype=result.get("archetype"),
        signal_score=result.get("signal_score"),
        liquidity_reliable=result.get("liquidity_reliable", True),
        confidence=result.get("confidence"),
        raw_analysis=result.get("raw_analysis"),
        error=result.get("error"),
    )
    session.add(snap)
    session.commit()
    return snap


def run_batch_analysis(
    session: Session,
    tickers: list[str],
    run_id: Optional[str] = None,
) -> str:
    """Run ORACLE analysis over a list of tickers. Returns the run_id for
    later retrieval. Each stock's result is saved to VedaRankingSnapshot.

    Caller should run this in a background thread for large universes —
    the method is synchronous and sequential.
    """
    if run_id is None:
        run_id = datetime.now(timezone.utc).strftime("run_%Y%m%d_%H%M%S")
    for ticker in tickers:
        result = analyze_one(ticker, run_id)
        save_ranking_snapshot(session, ticker, run_id, result)
    return run_id
