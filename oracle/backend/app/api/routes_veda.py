"""VEDA API endpoints (§9): multi-stock ranking, sector views, catalyst
tracking, portfolio aggregation, and the Sovrenn 7-point screen.

All endpoints are synchronous. Batch analysis runs sequentially and reports
progress via a simple status endpoint — no Celery/Redis needed for the
single-user case. A large universe (>50 stocks) should be analyzed as a
background thread; the UI can poll /api/veda/status/{run_id} for progress.
"""

import logging
import threading
from datetime import datetime, timezone
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import require_user
from app.api.schemas import WeightsInput
from app.api.routes import _run_analysis
from app.db.models import (
    VedaCatalystEvent,
    VedaPortfolioHolding,
    VedaRankingSnapshot,
    VedaUniverseStock,
)
from app.db.session import get_session
from app.veda.engine import analyze_one, run_batch_analysis, save_ranking_snapshot
from app.veda.sovrenn_screen import run_sovrenn_screen, sovrenn_verdict_label

router = APIRouter(prefix="/api/veda")
logger = logging.getLogger(__name__)

# ─── In-memory batch status (simple; survives no restart) ─────────────
_batch_progress: dict[str, dict] = {}


def _batch_worker(tickers: list[str], run_id: str):
    """Background worker that runs batch analysis and updates progress."""
    session = get_session()
    try:
        total = len(tickers)
        for i, ticker in enumerate(tickers):
            _batch_progress[run_id] = {"status": "running", "done": i, "total": total, "current": ticker}
            try:
                result = analyze_one(ticker, run_id)
                save_ranking_snapshot(session, ticker, run_id, result)
            except Exception as exc:
                logger.warning("VEDA batch: %s failed — %s", ticker, exc)
                # Still save an error snapshot so the UI shows it
                save_ranking_snapshot(session, ticker, run_id, {"ticker": ticker, "error": str(exc)})
        _batch_progress[run_id] = {"status": "done", "done": total, "total": total, "current": None}
    finally:
        session.close()


# ─── Universe management (user-isolated) ────────────────────────────────
# Every universe endpoint requires a user_id (auto-generated UUID stored in
# localStorage). New users start with an empty universe.

DEFAULT_USER_ID = "default"


@router.get("/universe")
def list_universe(user_id: str = Depends(require_user)):
    """All stocks in the user's VEDA research universe."""
    session = get_session()
    try:
        rows = (
            session.query(VedaUniverseStock)
            .filter_by(user_id=user_id, is_active=1)
            .order_by(VedaUniverseStock.ticker)
            .all()
        )
        return {"stocks": [{"ticker": r.ticker, "company_name": r.company_name, "sector": r.sector,
                            "notes": r.notes, "added_at": r.added_at.isoformat(),
                            "last_analyzed_at": r.last_analyzed_at.isoformat() if r.last_analyzed_at else None}
                           for r in rows]}
    finally:
        session.close()


@router.post("/universe")
def add_to_universe(
    user_id: str = Depends(require_user),
    ticker: str = Query(...),
    company_name: str = Query(None),
    sector: str = Query(None),
    notes: str = Query(None),
):
    """Add one stock to the user's universe. Idempotent — re-adding updates metadata."""
    session = get_session()
    try:
        existing = session.get(VedaUniverseStock, (user_id, ticker))
        if existing:
            if company_name is not None: existing.company_name = company_name
            if sector is not None: existing.sector = sector
            if notes is not None: existing.notes = notes
            existing.is_active = 1
        else:
            existing = VedaUniverseStock(
                user_id=user_id, ticker=ticker,
                company_name=company_name, sector=sector,
                notes=notes, added_at=datetime.now(timezone.utc),
            )
            session.add(existing)
        session.commit()
        return {"status": "added", "ticker": ticker}
    finally:
        session.close()


@router.delete("/universe/{ticker}")
def remove_from_universe(ticker: str, user_id: str = Depends(require_user)):
    """Soft-delete a stock from the user's universe (sets is_active=0)."""
    session = get_session()
    try:
        row = session.get(VedaUniverseStock, (user_id, ticker))
        if row:
            row.is_active = 0
            session.commit()
        return {"status": "removed", "ticker": ticker}
    finally:
        session.close()


# ─── Batch analysis ───────────────────────────────────────────────────

@router.post("/analyze")
def trigger_batch_analysis(user_id: str = Depends(require_user)):
    """Run ORACLE analysis on all active stocks in the user's universe. Returns a
    run_id immediately — the analysis runs in the background. Poll
    /api/veda/status/{run_id} for completion."""
    session = get_session()
    try:
        tickers = [r.ticker for r in session.query(VedaUniverseStock)
                   .filter_by(user_id=user_id, is_active=1).all()]
        if not tickers:
            raise HTTPException(status_code=400, detail="Universe is empty — add stocks first")
    finally:
        session.close()

    from datetime import datetime as dt
    run_id = dt.now(timezone.utc).strftime("run_%Y%m%d_%H%M%S")
    _batch_progress[run_id] = {"status": "starting", "done": 0, "total": len(tickers), "current": None}
    t = threading.Thread(target=_batch_worker, args=(tickers, run_id), daemon=True)
    t.start()
    return {"run_id": run_id, "total_stocks": len(tickers), "status": "started"}


@router.get("/analyze/status/{run_id}")
def batch_status(run_id: str):
    """Poll batch analysis progress."""
    progress = _batch_progress.get(run_id)
    if progress is None:
        # Check if results exist for this run (completed before restart)
        session = get_session()
        try:
            count = session.query(VedaRankingSnapshot).filter_by(run_id=run_id).count()
            if count > 0:
                progress = {"status": "done", "done": count, "total": count, "current": None}
            else:
                raise HTTPException(status_code=404, detail=f"Unknown run_id: {run_id}")
        finally:
            session.close()
    return progress


@router.post("/analyze/one/{ticker}")
def analyze_one_stock(ticker: str, user_id: str = Depends(require_user)):
    """Run ORACLE analysis on one stock immediately and save to latest run."""
    session = get_session()
    try:
        run_id = datetime.now(timezone.utc).strftime("run_%Y%m%d_%H%M%S")
        result = analyze_one(ticker, run_id)
        save_ranking_snapshot(session, ticker, run_id, result)
        if result.get("error"):
            return {"ticker": ticker, "status": "error", "error": result["error"]}
        # Add to universe if not already
        existing = session.get(VedaUniverseStock, (user_id, ticker))
        if not existing:
            session.add(VedaUniverseStock(user_id=user_id, ticker=ticker,
                                          company_name=result.get("company_name"),
                                          added_at=datetime.now(timezone.utc)))
            session.commit()
        return {"ticker": ticker, "status": "analyzed", "upside_pct": result.get("upside_pct")}
    finally:
        session.close()


# ─── Ranking & Sovrenn screen ─────────────────────────────────────────

@router.get("/ranking")
def get_ranking(
    run_id: str = Query(None),
    sort_by: str = Query("upside_pct"),
    sort_dir: str = Query("desc"),
    min_upside: float = Query(None),
    sector_filter: str = Query(default=None),
):
    """Rank all analyzed stocks. Returns a table with sovrenn screen results
    attached. Defaults to the most recent run_id if not specified."""
    session = get_session()
    try:
        if run_id is None:
            latest = session.query(VedaRankingSnapshot.run_id).order_by(
                VedaRankingSnapshot.analyzed_at.desc()).first()
            if latest is None:
                return {"stocks": [], "run_id": None}
            run_id = latest[0]

        query = session.query(VedaRankingSnapshot).filter_by(run_id=run_id)
        if sector_filter:
            query = query.filter(VedaRankingSnapshot.sector == sector_filter)

        rows = query.all()
        stocks = []
        for r in rows:
            sovrenn = run_sovrenn_screen(r.raw_analysis) if r.raw_analysis and not r.is_error else None
            sovrenn_dict = asdict(sovrenn) if sovrenn else None
            # Derived display fields — used directly by the ranking table UI
            total_applicable = sovrenn.total_applicable if sovrenn else 0
            passes = sovrenn.passes if sovrenn else 0
            screen_score = round(passes / total_applicable * 100) if total_applicable > 0 else None
            upside = r.upside_pct or 0
            valuation_band = "undervalued" if upside > 15 else "overvalued" if upside < -5 else "fair"
            stocks.append({
                "ticker": r.ticker,
                "company_name": r.company_name,
                "sector": r.sector,
                "current_price": r.current_price,
                "fair_value_base": r.fair_value_base,
                "analyzed_at": r.analyzed_at.isoformat() if r.analyzed_at else None,
                "upside_pct": r.upside_pct,
                "margin_of_safety_pct": r.margin_of_safety_pct,
                "mos_flag": bool(r.mos_flag),
                "archetype": r.archetype,
                "annualized_vol": r.annualized_vol,
                "signal_score": r.signal_score,
                "liquidity_reliable": bool(r.liquidity_reliable),
                "error": r.error,
                "sovrenn": sovrenn_dict,
                # Flat convenience fields consumed by RankingTable.jsx
                "screen_score": screen_score,
                "valuation_band": valuation_band,
                "ytd_return": None,   # not computable without per-stock YTD history; placeholder
            })

        # Sort
        rev = sort_dir == "desc"
        if sort_by == "ticker":
            stocks.sort(key=lambda x: x.get("ticker", ""), reverse=rev)
        else:
            stocks.sort(key=lambda x: x.get(sort_by, 0) or 0, reverse=rev)

        if min_upside is not None:
            stocks = [s for s in stocks if (s.get("upside_pct") or 0) >= min_upside]

        scores = [s["screen_score"] for s in stocks if s["screen_score"] is not None]
        scores.sort()
        median_score = scores[len(scores) // 2] if scores else None
        vols = [s["annualized_vol"] for s in stocks if s["annualized_vol"] is not None]
        avg_vol = round(sum(vols) / len(vols) * 100, 1) if vols else None

        return {"stocks": stocks, "run_id": run_id, "count": len(stocks),
                "median_screen_score": median_score, "system_volatility": avg_vol}
    finally:
        session.close()


@router.get("/ranking/sectors")
def sector_aggregation(run_id: str = Query(None)):
    """Aggregate ranking results by sector for the sector view."""
    ranking = get_ranking(run_id=run_id, sort_by="upside_pct", sort_dir="desc", min_upside=None, sector_filter=None)
    stocks = ranking.get("stocks", [])
    sectors: dict[str, dict] = {}
    for s in stocks:
        sec = s.get("sector") or "Unknown"
        if sec not in sectors:
            sectors[sec] = {"sector": sec, "stocks": [], "count": 0, "avg_upside": 0,
                            "total_mos_flags": 0, "n_bullish": 0, "n_bearish": 0,
                            "gates_passed": 0, "gates_total": 0}
        g = sectors[sec]
        g["stocks"].append(s["ticker"])
        g["count"] += 1
        g["avg_upside"] += (s.get("upside_pct") or 0)
        if s.get("mos_flag"): g["total_mos_flags"] += 1
        if s.get("signal_score") == "bullish": g["n_bullish"] += 1
        if s.get("signal_score") == "bearish": g["n_bearish"] += 1
        checks = s.get("sovrenn", {}).get("checks", []) if isinstance(s.get("sovrenn"), dict) else []
        for c in checks:
            g["gates_total"] += 1
            if c.get("result") == "pass":
                g["gates_passed"] += 1

    for g in sectors.values():
        if g["count"] > 0:
            g["avg_upside"] = round(g["avg_upside"] / g["count"], 1)

    return {"sectors": sorted(sectors.values(), key=lambda x: x["avg_upside"], reverse=True),
            "run_id": ranking.get("run_id")}


# ─── Catalyst tracker ─────────────────────────────────────────────────

@router.get("/catalysts")
def list_catalysts(ticker: str = Query(None)):
    """List catalyst events. Optionally filter by ticker."""
    session = get_session()
    try:
        q = session.query(VedaCatalystEvent)
        if ticker:
            q = q.filter_by(ticker=ticker)
        rows = q.order_by(VedaCatalystEvent.event_date.desc()).all()
        return {"catalysts": [{
            "id": r.id, "ticker": r.ticker, "event_type": r.event_type,
            "headline": r.headline, "description": r.description,
            "source_url": r.source_url, "event_date": r.event_date,
            "estimated_value_inr": r.estimated_value_inr, "materiality": r.materiality,
            "created_at": r.created_at.isoformat(),
        } for r in rows]}
    finally:
        session.close()


@router.post("/catalysts")
def add_catalyst(
    ticker: str = Query(...),
    event_type: str = Query(...),
    headline: str = Query(...),
    description: str = Query(None),
    source_url: str = Query(None),
    event_date: str = Query(None),
    estimated_value_inr: float = Query(None),
    materiality: str = Query(None),
):
    """Log a catalyst event for a stock."""
    session = get_session()
    try:
        ev = VedaCatalystEvent(
            ticker=ticker, event_type=event_type, headline=headline,
            description=description, source_url=source_url,
            event_date=event_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            estimated_value_inr=estimated_value_inr, materiality=materiality,
            created_at=datetime.now(timezone.utc),
        )
        session.add(ev)
        session.commit()
        return {"status": "added", "id": ev.id}
    finally:
        session.close()


# ─── Portfolio holdings ────────────────────────────────────────────────

@router.get("/portfolio")
def portfolio_summary(run_id: str = Query(None), user_id: str = Depends(require_user)):
    """Aggregate portfolio holdings with current ranking data."""
    session = get_session()
    try:
        holdings = session.query(VedaPortfolioHolding).filter_by(user_id=user_id).all()
        if not holdings:
            return {"holdings": [], "total_value": 0, "total_cost": 0, "unrealised_pnl": 0,
                    "sector_exposure": {}, "top_holdings": []}

        # Get latest ranking run for current prices
        if run_id is None:
            latest = session.query(VedaRankingSnapshot.run_id).order_by(
                VedaRankingSnapshot.analyzed_at.desc()).first()
            run_id = latest[0] if latest else None

        tickers = [h.ticker for h in holdings]
        rankings = {}
        if run_id:
            for r in session.query(VedaRankingSnapshot).filter(
                    VedaRankingSnapshot.run_id == run_id,
                    VedaRankingSnapshot.ticker.in_(tickers)).all():
                rankings[r.ticker] = r

        result_holdings = []
        total_value = 0
        total_cost = 0
        sector_exposure: dict[str, float] = {}

        for h in holdings:
            r = rankings.get(h.ticker)
            current_price = r.current_price if r else None
            value = (current_price * h.shares) if current_price and h.shares else 0
            cost = (h.avg_cost_per_share * h.shares) if h.avg_cost_per_share and h.shares else 0
            total_value += value
            total_cost += cost

            sec = r.sector if r else "Unknown"
            sector_exposure[sec] = sector_exposure.get(sec, 0) + value

            result_holdings.append({
                "ticker": h.ticker,
                "shares": h.shares,
                "avg_cost": h.avg_cost_per_share,
                "current_price": current_price,
                "current_value": value,
                "total_cost": cost,
                "unrealised_pnl": value - cost if value and cost else None,
                "unrealised_pnl_pct": ((value - cost) / cost * 100) if value and cost and cost > 0 else None,
                "upside_pct": r.upside_pct if r else None,
                "sector": sec,
                "signal_score": r.signal_score if r else None,
            })

        top_holdings = sorted(result_holdings, key=lambda x: x.get("current_value", 0) or 0, reverse=True)[:5]

        # ── Portfolio intelligence — ORVE scores, concentration, weak links ──
        intel_block = None
        try:
            score_vals: list[tuple[float, float, str, str, str, str]] = []  # (score, value_weight, ticker, verdict, sector, company_name)
            for h in holdings:
                r = rankings.get(h.ticker)
                if r is None or r.is_error or not r.raw_analysis:
                    continue
                ra = r.raw_analysis
                intel = ra.get("intelligence") or {}
                score = intel.get("orve_score")
                if score is None:
                    continue
                company_name = ra.get("company_name") or h.ticker
                verdict = intel.get("verdict") or "WATCH"
                sec = r.sector or "Unknown"
                value = (r.current_price * h.shares) if r.current_price and h.shares else 0
                score_vals.append((score, value, h.ticker, verdict, sec, company_name))

            if score_vals:
                total_val = max(sum(v for _, v, *__ in score_vals), 1)
                weighted_score = sum(s * (v / total_val) for s, v, *__ in score_vals)

                verdict_mix = {"BUY": 0, "WATCH": 0, "AVOID": 0}
                for _, _, _, vd, *_ in score_vals:
                    if vd in verdict_mix:
                        verdict_mix[vd] += 1

                # Concentration: holdings > 25% of portfolio
                concentration = []
                for s, v, tk, vd, sc, cn in score_vals:
                    wp = v / total_val * 100
                    if wp > 25:
                        concentration.append({"ticker": tk, "weight_pct": round(wp, 1), "company_name": cn})

                # Sector concentration: sectors > 35%
                sector_value: dict[str, float] = {}
                sector_tickers: dict[str, list[str]] = {}
                for s, v, tk, vd, sc, cn in score_vals:
                    sector_value[sc] = sector_value.get(sc, 0) + v
                    sector_tickers.setdefault(sc, []).append(tk)
                sector_concentration = []
                for sec_name, sec_val in sector_value.items():
                    sec_wp = sec_val / total_val * 100
                    if sec_wp > 35:
                        sector_concentration.append({
                            "sector": sec_name, "weight_pct": round(sec_wp, 1),
                            "tickers": sector_tickers.get(sec_name, []),
                        })

                # Weak links: AVOID or score < 50
                weak_links = []
                for s, v, tk, vd, sc, cn in score_vals:
                    if vd == "AVOID" or s < 50:
                        intel = (rankings.get(tk).raw_analysis.get("intelligence") or {}) if rankings.get(tk) else {}
                        reds = intel.get("red_flags") or []
                        top_flag = reds[0] if reds else ("Score below 50 — review fundamentals" if s < 50 else "AVOID verdict")
                        wp = v / total_val * 100 if total_val else 0
                        weak_links.append({
                            "ticker": tk, "company_name": cn, "orve_score": round(s, 1),
                            "verdict": vd, "weight_pct": round(wp, 1), "top_red_flag": top_flag,
                        })
                weak_links.sort(key=lambda x: x["orve_score"])

                # Aggregate risk flags
                risk_flags = []
                for c in concentration:
                    risk_flags.append(f"{c['weight_pct']:.0f}% of portfolio in {c['ticker']} — concentration risk")
                for sc in sector_concentration:
                    risk_flags.append(f"{sc['weight_pct']:.0f}% in {sc['sector']} — sector concentration risk")
                pledge_count = 0
                for h in holdings:
                    r = rankings.get(h.ticker)
                    if r and r.raw_analysis:
                        fr = r.raw_analysis.get("_screener_fundamentals_raw") or {}
                        if fr.get("pledged_pct") and float(fr["pledged_pct"]) > 15:
                            pledge_count += 1
                if pledge_count:
                    risk_flags.append(f"{pledge_count} holding{'s' if pledge_count > 1 else ''} with promoter pledge > 15%")

                intel_block = {
                    "weighted_orve_score": round(weighted_score, 1),
                    "verdict_mix": verdict_mix,
                    "concentration": concentration,
                    "sector_concentration": sector_concentration,
                    "weak_links": weak_links,
                    "aggregate_risk_flags": risk_flags,
                }
        except Exception:
            intel_block = None

        return {
            "holdings": result_holdings,
            "top_holdings": top_holdings,
            "total_value": total_value,
            "total_cost": total_cost,
            "unrealised_pnl": total_value - total_cost if total_value and total_cost else 0,
            "sector_exposure": {k: {"value": v, "pct": (v / total_value * 100) if total_value else 0}
                                for k, v in sector_exposure.items()},
            "intelligence": intel_block,
        }
    finally:
        session.close()


@router.get("/portfolio/risk")
def portfolio_risk(run_id: str = Query(None), user_id: str = Depends(require_user),
                    period: str = Query("1y")):
    """Correlation-aware risk decomposition — each position's share of
    portfolio VARIANCE, not just its share of capital. Complements the
    capital-weight concentration check already in /portfolio."""
    from app.intelligence.portfolio_risk import compute_portfolio_risk

    session = get_session()
    try:
        holdings = session.query(VedaPortfolioHolding).filter_by(user_id=user_id).all()
        if not holdings:
            return {"available": False, "reason": "No holdings in portfolio"}

        if run_id is None:
            latest = session.query(VedaRankingSnapshot.run_id).order_by(
                VedaRankingSnapshot.analyzed_at.desc()).first()
            run_id = latest[0] if latest else None

        tickers = [h.ticker for h in holdings]
        rankings = {}
        if run_id:
            for r in session.query(VedaRankingSnapshot).filter(
                    VedaRankingSnapshot.run_id == run_id,
                    VedaRankingSnapshot.ticker.in_(tickers)).all():
                rankings[r.ticker] = r

        risk_inputs = []
        for h in holdings:
            r = rankings.get(h.ticker)
            risk_inputs.append({
                "ticker": h.ticker,
                "shares": h.shares,
                "current_price": r.current_price if r else None,
            })

        try:
            return compute_portfolio_risk(risk_inputs, period=period)
        except Exception as exc:
            logger.warning("portfolio_risk computation failed: %s", exc)
            return {"available": False, "reason": "Computation error"}
    finally:
        session.close()


@router.post("/portfolio/holdings")
def add_holding(
    ticker: str = Query(...),
    shares: float = Query(...),
    avg_cost_per_share: float = Query(None),
    notes: str = Query(None),
    user_id: str = Depends(require_user),
):
    """Add or update a portfolio holding. Upserts on (user_id, ticker)."""
    session = get_session()
    try:
        existing = session.get(VedaPortfolioHolding, (user_id, ticker))
        now = datetime.now(timezone.utc)
        if existing:
            existing.shares = shares
            if avg_cost_per_share is not None: existing.avg_cost_per_share = avg_cost_per_share
            if notes is not None: existing.notes = notes
            existing.updated_at = now
        else:
            existing = VedaPortfolioHolding(user_id=user_id, ticker=ticker, shares=shares,
                                            avg_cost_per_share=avg_cost_per_share,
                                            notes=notes, added_at=now, updated_at=now)
            session.add(existing)
        session.commit()
        return {"status": "saved", "ticker": ticker}
    finally:
        session.close()


def _cards_from_snapshots(session, limit: int) -> list[dict]:
    """Lightweight pick cards from the latest ORVE Score snapshot per ticker.
    Keeps the Top Picks tab alive without a live batch run — score + verdict +
    price only (no fair-value math), tagged as snapshot-sourced."""
    from app.db.models import OrveScoreSnapshot
    rows = session.query(OrveScoreSnapshot).all()
    latest: dict = {}
    for s in rows:
        cur = latest.get(s.ticker)
        if cur is None or s.snapshot_date > cur.snapshot_date:
            latest[s.ticker] = s
    ranked = sorted(latest.values(), key=lambda s: s.orve_score or 0, reverse=True)[:limit]
    cards = []
    for i, s in enumerate(ranked, 1):
        cards.append({
            "rank": i, "ticker": s.ticker, "company_name": s.company_name,
            "sector": s.sector, "verdict": s.verdict,
            "orve_score": round(s.orve_score, 1) if s.orve_score is not None else None,
            "current_price": s.price_at_snapshot, "fair_value": None,
            "upside_pct": None, "accumulation_below": None, "in_accumulation_range": None,
            "horizon_years": 3, "why": None, "flip_triggers": [],
            "as_of": s.snapshot_date, "source": "snapshot",
        })
    return cards


@router.get("/top-picks")
def get_top_picks(limit: int = Query(20, ge=1, le=100)):
    """Today's best-rated stocks. Serves the latest stored nightly batch run if
    present (rich cards), else falls back to ranking existing score snapshots."""
    from app.db.models import VedaStoredReport
    session = get_session()
    try:
        stored = (session.query(VedaStoredReport)
                  .filter_by(report_type="top_picks")
                  .order_by(VedaStoredReport.generated_at.desc()).first())
        if stored and stored.content and stored.content.get("picks"):
            picks = stored.content["picks"][:limit]
            return {"picks": picks, "generated_at": stored.generated_at.isoformat(),
                    "source": "batch", "considered": stored.content.get("considered")}
        return {"picks": _cards_from_snapshots(session, limit),
                "generated_at": None, "source": "snapshot"}
    finally:
        session.close()


@router.post("/top-picks/run")
def run_top_picks(top_n: int = Query(20, ge=1, le=100), universe_limit: int = Query(60, ge=1, le=500)):
    """Run the full pick-card batch over a real market universe and store it.
    Heavy (one analysis per ticker) — meant for the nightly scheduler.

    Universe sourced from PeerUniverse (~1,500+ real NSE stocks, built for
    peer comparison), ranked by market cap, NOT from OrveScoreSnapshot —
    that table only contains tickers someone has already analysed, which is
    a real chicken-and-egg bug: caught live when a manual run only ever
    re-ranked the same handful of mega-caps already stress-tested that
    session, all scoring AVOID, because the "universe" never actually
    reached beyond what had already been looked at. Falls back to
    OrveScoreSnapshot only if PeerUniverse isn't built yet.
    """
    from app.db.models import OrveScoreSnapshot, VedaStoredReport
    from app.intelligence.top_picks import run_batch
    from app.veda.quality_gate import run_quality_gate
    from app.peers.universe import PeerUniverse

    session = get_session()
    try:
        universe = [t[0] for t in
                    session.query(PeerUniverse.ticker)
                    .order_by(PeerUniverse.market_cap.desc())
                    .limit(universe_limit).all()]
        if not universe:
            universe = [t[0] for t in session.query(OrveScoreSnapshot.ticker).distinct()][:universe_limit]
    finally:
        session.close()

    if not universe:
        return {"picks": [], "considered": 0, "note": "No analysed tickers yet to build a universe from."}

    def _quality(t):
        # Returns the full QualityGateResult (not just .passed) — run_batch
        # now uses this as an informational badge on each card, not a hard
        # pre-filter, so the result's .passed/.failing_checks need to survive.
        try:
            return run_quality_gate(t)
        except Exception:
            return None  # don't let a gate error drop an otherwise good stock

    result = run_batch(universe, lambda t: _run_analysis(t, WeightsInput()), _quality, top_n=top_n)

    session = get_session()
    try:
        session.add(VedaStoredReport(report_type="top_picks", content=result))
        session.commit()
    finally:
        session.close()
    return result


@router.get("/factor-backtest")
def get_factor_backtest():
    """Serves the latest stored Factor Lens Backtest run. See
    app/intelligence/factor_backtest.py for full methodology/scoping notes —
    each run takes minutes (one full statement + price fetch per ticker),
    so this always serves a cached result rather than computing on request."""
    from app.db.models import VedaStoredReport
    session = get_session()
    try:
        stored = (session.query(VedaStoredReport)
                  .filter_by(report_type="factor_backtest")
                  .order_by(VedaStoredReport.generated_at.desc()).first())
        if stored and stored.content:
            return {**stored.content, "generated_at": stored.generated_at.isoformat()}
        return {"available": False, "reason": "No backtest run stored yet — trigger /factor-backtest/run once."}
    finally:
        session.close()


@router.post("/factor-backtest/run")
def run_factor_backtest_endpoint(universe_limit: int = Query(80, ge=10, le=300)):
    """Runs the Factor Lens Backtest over the peer universe and stores the
    result. Heavy — meant for a periodic scheduler job or a manual trigger,
    not a per-page-load call (each ticker needs a full statement + max-period
    price fetch, ~minutes total for a real universe size)."""
    from app.db.models import PeerUniverse, VedaStoredReport
    from app.intelligence.factor_backtest import run_factor_backtest
    from dataclasses import asdict as _asdict

    session = get_session()
    try:
        tickers = [t[0] for t in
                   session.query(PeerUniverse.ticker)
                   .order_by(PeerUniverse.market_cap.desc())
                   .limit(universe_limit).all()]
    finally:
        session.close()

    if not tickers:
        return {"available": False, "reason": "Peer universe not built yet — check /peers/universe/status."}

    result = run_factor_backtest(tickers)
    payload = _asdict(result)
    payload["quintiles"] = [_asdict(q) for q in result.quintiles]

    session = get_session()
    try:
        session.add(VedaStoredReport(report_type="factor_backtest", content=payload))
        session.commit()
    finally:
        session.close()
    return payload


@router.get("/delisting-history")
def get_delisting_history():
    """Serves the latest stored delisting/exit history run. See
    app/intelligence/delisting_analysis.py for the honest scoping note —
    this reports price trajectory before exit, not a merger/distress
    classification (we don't have the corporate-actions data for that yet)."""
    from app.db.models import VedaStoredReport
    session = get_session()
    try:
        stored = (session.query(VedaStoredReport)
                  .filter_by(report_type="delisting_history")
                  .order_by(VedaStoredReport.generated_at.desc()).first())
        if stored and stored.content:
            return {**stored.content, "generated_at": stored.generated_at.isoformat()}
        return {"available": False, "reason": "No run stored yet — trigger /delisting-history/run once."}
    finally:
        session.close()


@router.post("/delisting-history/run")
def run_delisting_history(limit: int = Query(500, ge=10, le=2000)):
    """Scans our own price database for stocks that stopped trading and
    stores the result. Cheap relative to factor-backtest (pure SQL, no
    per-ticker network fetches) but still worth caching since it scans the
    full eod_prices table."""
    from app.db.models import VedaStoredReport
    from app.intelligence.delisting_analysis import find_delisted_stocks
    from dataclasses import asdict as _asdict

    result = find_delisted_stocks(limit=limit)
    payload = _asdict(result)
    payload["stocks"] = [_asdict(s) for s in result.stocks]

    session = get_session()
    try:
        session.add(VedaStoredReport(report_type="delisting_history", content=payload))
        session.commit()
    finally:
        session.close()
    return payload


@router.get("/crisis")
def list_crises():
    """The historical crisis windows the simulator can replay."""
    from app.intelligence.crisis import CRISES
    return {"crises": [{"key": c.key, "name": c.name, "start": c.start, "end": c.end,
                        "blurb": c.blurb} for c in CRISES.values()]}


@router.get("/crisis/{crisis_key}")
def simulate_crisis_endpoint(crisis_key: str, user_id: str = Depends(require_user)):
    """Replay this user's veda portfolio through a historical crisis."""
    from app.intelligence.crisis import simulate_for, CrisisResult
    session = get_session()
    try:
        holdings = [{"ticker": h.ticker, "shares": h.shares}
                    for h in session.query(VedaPortfolioHolding).filter_by(user_id=user_id).all()]
    finally:
        session.close()
    if not holdings:
        return CrisisResult(False, headline="No holdings to simulate",
                            detail="Add holdings to your portfolio to run the crisis simulator.").to_dict()
    return simulate_for(holdings, crisis_key).to_dict()


@router.post("/crisis/{crisis_key}")
def simulate_crisis_with_holdings(crisis_key: str, body: dict):
    """Replay an explicit set of holdings (from the local portfolio) through a
    historical crisis. body: {holdings: [{ticker, shares}]}."""
    from app.intelligence.crisis import simulate_for, CrisisResult
    raw = (body or {}).get("holdings") or []
    holdings = [{"ticker": (h.get("ticker") or "").upper(), "shares": h.get("shares") or 0}
                for h in raw if h.get("ticker")]
    if not holdings:
        return CrisisResult(False, headline="No holdings to simulate",
                            detail="Add holdings to your portfolio to run the crisis simulator.").to_dict()
    return simulate_for(holdings, crisis_key).to_dict()


@router.delete("/portfolio/holdings/{ticker}")
def remove_holding(ticker: str, user_id: str = Depends(require_user)):
    """Remove a portfolio holding."""
    session = get_session()
    try:
        row = session.get(VedaPortfolioHolding, (user_id, ticker))
        if row:
            session.delete(row)
            session.commit()
        return {"status": "removed", "ticker": ticker}
    finally:
        session.close()


# ─── Phase 5: Quality gate ─────────────────────────────────────────────

@router.get("/quality-gate/{ticker}")
def quality_gate(ticker: str):
    """Run the quality gate for a single ticker."""
    from app.veda.quality_gate import run_quality_gate
    result = run_quality_gate(ticker)
    return result.to_dict()


# ─── Phase 5: Hunting ground ───────────────────────────────────────────

@router.get("/hunting-ground/{ticker}")
def hunting_ground(ticker: str, min_cr: float = Query(500.0), max_cr: float = Query(5000.0)):
    """Check if a stock falls in the hunting ground market-cap band."""
    from app.veda.hunting_ground import check_hunting_ground
    from app.data import store
    mc = None
    try:
        info = store.ticker_info(ticker, use_session=True) or {}
        mc_raw = info.get("marketCap")
        if mc_raw:
            mc = mc_raw / 1e7
    except Exception:
        pass
    result = check_hunting_ground(ticker, market_cap_cr=mc, min_cr=min_cr, max_cr=max_cr)
    return result.to_dict()


# ─── Phase 5: Position sizing ──────────────────────────────────────────

@router.post("/position-size")
def position_size(
    ticker: str = Query(...),
    portfolio_value: float = Query(1_000_000),
    current_position_pct: float = Query(0.0),
    current_sector_pct: float = Query(0.0),
):
    """Compute ¼-Kelly position size for a ticker."""
    from app.veda.position_sizing import PositionSizingInput, compute_position_size
    from app.api.routes import _run_analysis
    from app.veda.engine import _load_saved_weights

    analysis = _run_analysis(ticker, _load_saved_weights(ticker))
    b = analysis.get("blended", {})
    cone = analysis.get("volatility_cone", {})
    mos = b.get("margin_of_safety_pct")
    vol = cone.get("annualized_volatility")
    liq = analysis.get("liquidity", {}).get("reliable")

    inp = PositionSizingInput(
        ticker=ticker,
        margin_of_safety_pct=mos,
        annualized_vol=vol,
        liquidity_reliable=liq,
        portfolio_value=portfolio_value,
        current_position_pct=current_position_pct,
        current_sector_pct=current_sector_pct,
    )
    result = compute_position_size(inp)
    return result.to_dict()


# ─── Phase 5: Rotation logic ───────────────────────────────────────────

@router.get("/rotation/{ticker}")
def rotation_check(ticker: str):
    """Evaluate rotation signal for a ticker."""
    from app.veda.rotation import evaluate_rotation, suggest_rotation_candidates
    from app.api.routes import _run_analysis
    from app.veda.engine import _load_saved_weights

    analysis = _run_analysis(ticker, _load_saved_weights(ticker))
    b = analysis.get("blended", {})
    signal = evaluate_rotation(
        ticker=ticker,
        current_price=analysis.get("current_price"),
        fair_value=b.get("base"),
        upside_pct=b.get("upside_pct_base"),
    )
    return {"signal": signal.detail, "rotation_candidates": []}


# ─── Phase 5: Calibration ──────────────────────────────────────────────

@router.get("/calibration")
def calibration_readout():
    """Compute calibration readout against benchmarks."""
    from app.veda.calibration import compute_calibration

    session = get_session()
    try:
        holdings = session.query(VedaPortfolioHolding).filter_by(user_id=DEFAULT_USER_ID).all()
        latest_run = session.query(VedaRankingSnapshot.run_id).order_by(
            VedaRankingSnapshot.analyzed_at.desc()).first()
        snapshots = []
        if latest_run:
            snapshots = session.query(VedaRankingSnapshot).filter_by(run_id=latest_run[0]).all()
        result = compute_calibration(
            [{"ticker": h.ticker, "current_value": 0, "cost_basis": 0} for h in holdings],
            [{"ticker": s.ticker, "upside_pct": s.upside_pct, "mos_flag": bool(s.mos_flag)} for s in snapshots],
        )
        return result.to_dict()
    finally:
        session.close()


# ─── Phase 6: Reporting (EOD / EOW / Macro) ────────────────────────────

@router.get("/report/eod")
def eod_report():
    """End-of-day portfolio report with live portfolio data."""
    from app.veda.reporting import build_eod_report
    try:
        session = get_session()
    except Exception:
        return {"portfolio_value": None, "daily_pnl": None, "top_gainers": [], "top_losers": [], "market_movers": [], "variance_flags": []}
    try:
        holdings = session.query(VedaPortfolioHolding).filter_by(user_id=DEFAULT_USER_ID).all()
        latest_run = session.query(VedaRankingSnapshot.run_id).order_by(
            VedaRankingSnapshot.analyzed_at.desc()).first()
        snapshots = []
        if latest_run:
            snapshots = session.query(VedaRankingSnapshot).filter_by(run_id=latest_run[0]).all()
        rankings = {s.ticker: s for s in snapshots}
        portfolio_holdings = []
        for h in holdings:
            r = rankings.get(h.ticker)
            current_price = r.current_price if r else None
            value = (current_price * h.shares) if current_price and h.shares else 0
            cost = (h.avg_cost_per_share * h.shares) if h.avg_cost_per_share and h.shares else 0
            portfolio_holdings.append({
                "ticker": h.ticker, "company_name": h.ticker,
                "current_value": value, "cost_basis": cost,
            })
        result = build_eod_report(
            portfolio_holdings,
            [{"ticker": s.ticker, "upside_pct": s.upside_pct, "current_price": s.current_price} for s in snapshots],
        )
        return result.to_dict()
    except Exception:
        return {"portfolio_value": None, "daily_pnl": None, "top_gainers": [], "top_losers": [], "market_movers": [], "variance_flags": []}
    finally:
        session.close()


@router.get("/report/eow")
def eow_report():
    """End-of-week portfolio report with live portfolio data."""
    from app.veda.reporting import build_eow_report
    try:
        session = get_session()
    except Exception:
        return {"portfolio_value": None, "weekly_pnl": None, "gainers": [], "losers": [], "variance_flags": []}
    try:
        holdings = session.query(VedaPortfolioHolding).filter_by(user_id=DEFAULT_USER_ID).all()
        latest_run = session.query(VedaRankingSnapshot.run_id).order_by(
            VedaRankingSnapshot.analyzed_at.desc()).first()
        snapshots = []
        if latest_run:
            snapshots = session.query(VedaRankingSnapshot).filter_by(run_id=latest_run[0]).all()
        rankings = {s.ticker: s for s in snapshots}
        portfolio_holdings = []
        for h in holdings:
            r = rankings.get(h.ticker)
            current_price = r.current_price if r else None
            value = (current_price * h.shares) if current_price and h.shares else 0
            cost = (h.avg_cost_per_share * h.shares) if h.avg_cost_per_share and h.shares else 0
            portfolio_holdings.append({
                "ticker": h.ticker, "company_name": h.ticker,
                "current_value": value, "cost_basis": cost, "sector": r.sector if r else "Other",
            })
        result = build_eow_report(
            portfolio_holdings,
            [{"ticker": s.ticker, "upside_pct": s.upside_pct, "current_price": s.current_price} for s in snapshots],
        )
        return result.to_dict()
    except Exception:
        return {"portfolio_value": None, "weekly_pnl": None, "gainers": [], "losers": [], "variance_flags": []}
    finally:
        session.close()


@router.get("/report/macro")
def macro_report():
    """Macro market snapshot."""
    from app.veda.reporting import build_macro_report
    try:
        result = build_macro_report()
        return result.to_dict()
    except Exception:
        return {"nifty_level": None, "sensex_level": None, "usdinr": None, "macro_indicators": []}


# ─── Bucket A: Sector-relative valuation ────────────────────────────────

@router.get("/sector-relative")
def sector_relative(run_id: str = Query(None)):
    """Compare each stock's trailing PE to its sector median."""
    from app.veda.intel import sector_relative_valuations
    results = sector_relative_valuations(run_id)
    return {"stocks": results, "count": len(results)}


# ─── Bucket A: Historical valuation bands ───────────────────────────────

@router.get("/valuation-bands/{ticker}")
def valuation_bands_endpoint(ticker: str):
    """5-year PE/PB historical bands for a ticker."""
    from app.veda.intel import valuation_bands
    return valuation_bands(ticker)


# ─── Bucket A: Watchlist alert flags ────────────────────────────────────

@router.get("/alerts")
def watchlist_alerts_endpoint():
    """What changed since the last ranking run."""
    from app.veda.intel import watchlist_alerts
    alerts = watchlist_alerts()
    return {"alerts": alerts, "count": len(alerts)}


# ─────────────────────────────────────────────────────────────────────────────
# SCREENER  /api/veda/screener
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/screener")
def screener(
    verdict: str = Query(None),          # BUY | WATCH | AVOID
    sector: str = Query(None),
    min_score: float = Query(None),
    max_score: float = Query(None),
    min_upside: float = Query(None),
    max_de: float = Query(None),         # debt/equity ratio (0-1 normalised)
    min_roe: float = Query(None),        # %
    min_roce: float = Query(None),       # %
    sort_by: str = Query("orve_score"),  # orve_score | upside_pct | roe | roce | moat_score
    sort_dir: str = Query("desc"),
    limit: int = Query(50),
):
    """Filter + rank the analysed universe by ORVE Score and fundamentals.
    Reads from VedaRankingSnapshot.raw_analysis (which carries the intelligence
    block produced by compute_orve_score).  Only stocks with a valid ORVE Score
    are returned."""
    session = get_session()
    try:
        # Latest run
        latest = (
            session.query(VedaRankingSnapshot.run_id)
            .order_by(VedaRankingSnapshot.analyzed_at.desc())
            .first()
        )
        if latest is None:
            return {"stocks": [], "total": 0, "sectors": []}
        run_id = latest[0]

        rows = session.query(VedaRankingSnapshot).filter_by(run_id=run_id).all()
        results = []
        sectors_seen = set()

        for r in rows:
            if r.is_error or not r.raw_analysis:
                continue
            ra = r.raw_analysis
            intel = ra.get("intelligence") or {}
            score = intel.get("orve_score")
            if score is None:
                continue

            pillars = intel.get("pillars") or {}
            fund = ra.get("fundamentals") or {}
            blended = ra.get("blended") or {}

            row_verdict = intel.get("verdict")
            row_sector = r.sector or fund.get("sector")
            row_roe = fund.get("return_on_equity")
            if row_roe is not None and abs(row_roe) < 5:
                row_roe = row_roe * 100
            row_de = fund.get("debt_to_equity")
            if row_de is not None and row_de > 5:
                row_de = row_de / 100
            row_roce = (ra.get("_screener_fundamentals_raw") or {}).get("roce_pct")
            row_upside = blended.get("upside_pct_base")

            # Apply filters
            if verdict and row_verdict != verdict:
                continue
            if sector and row_sector != sector:
                continue
            if min_score is not None and score < min_score:
                continue
            if max_score is not None and score > max_score:
                continue
            if min_upside is not None and (row_upside is None or row_upside < min_upside):
                continue
            if max_de is not None and row_de is not None and row_de > max_de:
                continue
            if min_roe is not None and (row_roe is None or row_roe < min_roe):
                continue
            if min_roce is not None and (row_roce is None or row_roce < min_roce):
                continue

            if row_sector:
                sectors_seen.add(row_sector)

            results.append({
                "ticker": r.ticker,
                "company_name": r.company_name,
                "sector": row_sector,
                "orve_score": round(score, 1),
                "verdict": row_verdict,
                "current_price": r.current_price,
                "upside_pct": row_upside,
                "roe": round(row_roe, 1) if row_roe is not None else None,
                "roce": round(row_roce, 1) if row_roce is not None else None,
                "de_ratio": round(row_de, 2) if row_de is not None else None,
                "pe": fund.get("trailing_pe"),
                "moat_score": (pillars.get("moat") or {}).get("score"),
                "value_score": (pillars.get("value") or {}).get("score"),
                "safety_score": (pillars.get("safety") or {}).get("score"),
                "green_flags": intel.get("green_flags") or [],
                "red_flags": intel.get("red_flags") or [],
                "analyzed_at": r.analyzed_at.isoformat() if r.analyzed_at else None,
            })

        # Sort
        rev = sort_dir == "desc"
        results.sort(key=lambda x: (x.get(sort_by) or 0), reverse=rev)
        results = results[:max(1, min(limit, 200))]

        return {
            "stocks": results,
            "total": len(results),
            "sectors": sorted(sectors_seen),
            "run_id": run_id,
        }
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────────────────────
# SCORE HISTORY  /api/veda/score-history/{ticker}
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/score-history/{ticker}")
def score_history(ticker: str):
    """Return the ORVE Score history for one ticker from OrveScoreSnapshot."""
    from app.db.models import OrveScoreSnapshot
    session = get_session()
    try:
        rows = (
            session.query(OrveScoreSnapshot)
            .filter_by(ticker=ticker.upper())
            .order_by(OrveScoreSnapshot.snapshot_date.asc())
            .all()
        )
        points = []
        for r in rows:
            pillars = r.pillars or {}
            points.append({
                "date": r.snapshot_date,
                "score": r.orve_score,
                "verdict": r.verdict,
                "price": r.price_at_snapshot,
                "pillars": pillars,
            })
        if not points:
            return {"ticker": ticker.upper(), "points": [], "trend": None}

        # Compute simple trend: compare last vs first score
        first, last = points[0]["score"], points[-1]["score"]
        delta = round(last - first, 1)
        trend = "improving" if delta >= 3 else "declining" if delta <= -3 else "stable"

        return {
            "ticker": ticker.upper(),
            "points": points,
            "trend": trend,
            "delta": delta,
            "first_date": points[0]["date"],
            "latest_score": last,
        }
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────────────────────
# SECTOR MEDIANS  /api/veda/sector-medians
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/sector-medians")
def sector_medians():
    """Return median ORVE Score + key metrics per sector from the latest run.
    Used by the sector-relative scoring enhancement."""
    session = get_session()
    try:
        latest = (
            session.query(VedaRankingSnapshot.run_id)
            .order_by(VedaRankingSnapshot.analyzed_at.desc())
            .first()
        )
        if latest is None:
            return {"sectors": {}}
        run_id = latest[0]
        rows = session.query(VedaRankingSnapshot).filter_by(run_id=run_id).all()

        from collections import defaultdict
        by_sector: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))

        for r in rows:
            if r.is_error or not r.raw_analysis:
                continue
            ra = r.raw_analysis
            intel = ra.get("intelligence") or {}
            fund = ra.get("fundamentals") or {}
            sector = r.sector or fund.get("sector")
            if not sector:
                continue

            score = intel.get("orve_score")
            pe = fund.get("trailing_pe")
            roe = fund.get("return_on_equity")
            if roe is not None and abs(roe) < 5:
                roe = roe * 100
            de = fund.get("debt_to_equity")
            if de is not None and de > 5:
                de = de / 100
            pillars = intel.get("pillars") or {}
            moat = (pillars.get("moat") or {}).get("score")

            if score is not None:
                by_sector[sector]["orve_score"].append(score)
            if pe is not None and 0 < pe < 200:
                by_sector[sector]["pe"].append(pe)
            if roe is not None:
                by_sector[sector]["roe"].append(roe)
            if de is not None:
                by_sector[sector]["de"].append(de)
            if moat is not None:
                by_sector[sector]["moat"].append(moat)

        def _median(vals):
            if not vals:
                return None
            s = sorted(vals)
            n = len(s)
            return round(s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2, 1)

        out = {}
        for sec, metrics in by_sector.items():
            out[sec] = {
                "n": len(metrics.get("orve_score", [])),
                "median_orve_score": _median(metrics.get("orve_score", [])),
                "median_pe": _median(metrics.get("pe", [])),
                "median_roe": _median(metrics.get("roe", [])),
                "median_de": _median(metrics.get("de", [])),
                "median_moat": _median(metrics.get("moat", [])),
            }
        return {"sectors": out}
    finally:
        session.close()
