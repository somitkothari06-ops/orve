"""Forward-cohort tracking for the ORVE Score — the honest alternative to a
backtest.

A naive historical backtest is *worse* than no backtest: without point-in-time
fundamentals it leaks look-ahead bias, and using today's surviving companies
bakes in survivorship bias — both flatter the score with returns it never could
have earned in real time. Instead we record every score with its date and price,
then measure realised forward returns as cohorts mature. Evidence is real,
out-of-sample, and accumulates from day one.

This module:
  • record_score_snapshot()  — called on every /analyze (idempotent per day)
  • compute_track_record()   — for matured snapshots, fetch the current price and
                                report realised forward returns grouped by verdict.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timezone

from app.db.models import OrveScoreAlert, OrveScoreSnapshot

logger = logging.getLogger(__name__)


def record_score_snapshot(session, analysis: dict) -> None:
    """Idempotently record today's ORVE Score for a ticker. Safe to call on every
    analyze — swallows all errors so it can never break the main response."""
    try:
        intel = (analysis or {}).get("intelligence") or {}
        score = intel.get("orve_score")
        if score is None:
            return

        ticker = analysis.get("ticker")
        if not ticker:
            return

        today = date.today().isoformat()
        pillars = {k: v.get("score") for k, v in (intel.get("pillars") or {}).items()}

        existing = (
            session.query(OrveScoreSnapshot)
            .filter_by(ticker=ticker, snapshot_date=today)
            .one_or_none()
        )
        if existing is not None:
            existing.orve_score = score
            existing.verdict = intel.get("verdict")
            existing.price_at_snapshot = analysis.get("current_price")
            existing.pillars = pillars
            existing.company_name = analysis.get("company_name")
            existing.sector = (analysis.get("fundamentals") or {}).get("sector")
            existing.captured_at = datetime.now(timezone.utc)
        else:
            session.add(OrveScoreSnapshot(
                ticker=ticker,
                snapshot_date=today,
                company_name=analysis.get("company_name"),
                sector=(analysis.get("fundamentals") or {}).get("sector"),
                orve_score=score,
                verdict=intel.get("verdict"),
                price_at_snapshot=analysis.get("current_price"),
                pillars=pillars,
            ))
        session.commit()
    except Exception as e:  # never let tracking break analysis
        logger.warning("record_score_snapshot failed: %s", e)
        try:
            session.rollback()
        except Exception:
            pass


# Cohort horizons in days
_HORIZONS = [30, 90, 180, 365]


def compute_track_record(session, max_price_fetches: int = 40) -> dict:
    """Measure realised forward returns for matured snapshots.

    For each snapshot old enough to have matured into a horizon bucket, fetch the
    current price and compute the return since the snapshot. Group by the verdict
    that was assigned at snapshot time. The output answers the honest question:
    *does a BUY verdict actually beat an AVOID, out of sample?*
    """
    from app.api.quote import get_quote

    def _current_price(ticker: str) -> float | None:
        try:
            q = get_quote(ticker)
            if q and not q.get("fetch_failed"):
                return q.get("price")
        except Exception:
            pass
        return None

    today = date.today()
    rows = session.query(OrveScoreSnapshot).all()

    # Gather snapshots that have matured into at least the shortest horizon.
    matured = []
    for r in rows:
        try:
            snap_date = datetime.fromisoformat(r.snapshot_date).date()
        except Exception:
            continue
        age = (today - snap_date).days
        if age >= _HORIZONS[0] and r.price_at_snapshot and r.price_at_snapshot > 0:
            matured.append((r, age))

    # Cap live price fetches to keep the endpoint responsive.
    matured.sort(key=lambda x: x[1], reverse=True)  # oldest (most informative) first
    matured = matured[:max_price_fetches]

    # verdict -> horizon -> list of returns
    buckets: dict[str, dict[int, list[float]]] = {
        "BUY": {h: [] for h in _HORIZONS},
        "WATCH": {h: [] for h in _HORIZONS},
        "AVOID": {h: [] for h in _HORIZONS},
    }
    samples = []
    price_cache: dict[str, float | None] = {}
    split_adj_cache: dict[str, float] = {}  # ticker -> cumulative split adjustment factor

    def _split_factor(ticker: str, since_date: date) -> float:
        """Return the cumulative price-adjustment factor for splits/bonuses since `since_date`.
        A 1:1 bonus means the share count doubled → prices halved → factor = 0.5."""
        if ticker in split_adj_cache:
            return split_adj_cache[ticker]
        factor = 1.0
        try:
            from app.data.corporate_actions import get_nse_corporate_actions
            ca = get_nse_corporate_actions(ticker)
            for split in ca.get("splits", []):
                split_date_str = split.get("date")
                if not split_date_str:
                    continue
                try:
                    split_date = datetime.fromisoformat(split_date_str).date()
                except Exception:
                    continue
                if split_date <= since_date:
                    continue  # split happened before snapshot, already priced in
                ratio = split.get("ratio", "")  # e.g. "1:1" or "2:5"
                if ratio and ":" in ratio:
                    parts = ratio.split(":")
                    new_shares = float(parts[0])
                    old_shares = float(parts[1])
                    if old_shares > 0:
                        factor *= old_shares / new_shares  # price per share goes down by this factor
        except Exception as e:
            logger.debug("split_factor for %s failed: %s", ticker, e)
        split_adj_cache[ticker] = factor
        return factor

    for r, age in matured:
        verdict = r.verdict if r.verdict in buckets else "WATCH"
        if r.ticker not in price_cache:
            price_cache[r.ticker] = _current_price(r.ticker)
        cur = price_cache[r.ticker]
        if cur is None or cur <= 0:
            continue
        snap_date = datetime.fromisoformat(r.snapshot_date).date()
        adj_factor = _split_factor(r.ticker, snap_date)
        # Adjust snapshot price for post-snapshot splits/bonuses
        adjusted_snap_price = r.price_at_snapshot * adj_factor
        ret = (cur - adjusted_snap_price) / adjusted_snap_price * 100
        # Attribute this observation to every horizon the snapshot has cleared.
        for h in _HORIZONS:
            if age >= h:
                buckets[verdict][h].append(ret)
        samples.append({
            "ticker": r.ticker,
            "company_name": r.company_name,
            "verdict": verdict,
            "score": r.orve_score,
            "snapshot_date": r.snapshot_date,
            "age_days": age,
            "price_then": round(r.price_at_snapshot, 2),
            "price_now": round(cur, 2),
            "return_pct": round(ret, 1),
        })

    def _summarise(by_h: dict[int, list[float]]) -> dict:
        out = {}
        for h, rets in by_h.items():
            out[str(h)] = {
                "n": len(rets),
                "avg_return_pct": round(sum(rets) / len(rets), 1) if rets else None,
                "win_rate_pct": round(sum(1 for x in rets if x > 0) / len(rets) * 100, 0) if rets else None,
            }
        return out

    total_tracked = session.query(OrveScoreSnapshot).count()
    earliest = min((r.snapshot_date for r in rows), default=None)

    return {
        "total_snapshots": total_tracked,
        "matured_measured": len(samples),
        "tracking_since": earliest,
        "horizons_days": _HORIZONS,
        "by_verdict": {v: _summarise(by_h) for v, by_h in buckets.items()},
        "samples": sorted(samples, key=lambda s: s["age_days"], reverse=True)[:30],
        "disclaimer": (
            "Forward returns are measured out-of-sample from the day each score was "
            "recorded — no look-ahead or survivorship bias. Early samples are small; "
            "treat the numbers as accumulating evidence, not proof."
        ),
    }


def _pillar_diffs(old_pillars: dict | None, new_pillars: dict | None) -> dict:
    """Return per-pillar delta (new - old) for all pillars present in either snapshot."""
    if not old_pillars and not new_pillars:
        return {}
    old_p = old_pillars or {}
    new_p = new_pillars or {}
    diffs = {}
    for name in set(old_p) | set(new_p):
        ov = old_p.get(name)
        nv = new_p.get(name)
        if ov is not None and nv is not None:
            diffs[name] = round(nv - ov, 1)
    return diffs


def _biggest_pillar_mover(old_pillars: dict | None, new_pillars: dict | None) -> str:
    """Return the pillar name with the largest absolute score drop."""
    if not old_pillars or not new_pillars:
        return ""
    best_drop = 0
    best_name = ""
    for name in set(old_pillars) | set(new_pillars):
        old_v = old_pillars.get(name)
        new_v = new_pillars.get(name)
        if old_v is not None and new_v is not None:
            drop = old_v - new_v
            if drop > best_drop:
                best_drop = drop
                best_name = name
    return best_name


def detect_score_changes(session) -> int:
    """Compare the two most-recent OrveScoreSnapshot rows per ticker and create
    OrveScoreAlert rows for verdict flips and material score moves.
    Returns the number of alerts created. Never raises."""
    created = 0
    try:
        from sqlalchemy import func

        # Get distinct tickers that have at least 2 snapshots
        tickers = (
            session.query(OrveScoreSnapshot.ticker)
            .group_by(OrveScoreSnapshot.ticker)
            .having(func.count(OrveScoreSnapshot.id) >= 2)
            .all()
        )

        for (ticker,) in tickers:
            # Load the two most-recent snapshots
            snaps = (
                session.query(OrveScoreSnapshot)
                .filter_by(ticker=ticker)
                .order_by(OrveScoreSnapshot.snapshot_date.desc())
                .limit(2)
                .all()
            )
            if len(snaps) < 2:
                continue

            old, new = snaps[1], snaps[0]  # old = earlier, new = later

            # Skip if same day (no real change yet)
            if old.snapshot_date == new.snapshot_date:
                continue

            # Determine pillar changes
            mover = _biggest_pillar_mover(old.pillars, new.pillars)
            diffs = _pillar_diffs(old.pillars, new.pillars)

            # Check for verdict flip
            if old.verdict and new.verdict and old.verdict != new.verdict:
                # Idempotency: dedupe on the *transition identity*, not on seen —
                # the two most-recent snapshots stay the same until the stock is
                # re-analysed, so keying on seen would re-fire this same flip on
                # every tick once the user marks it read.
                existing = (
                    session.query(OrveScoreAlert)
                    .filter_by(ticker=ticker, kind="verdict_flip",
                               old_verdict=old.verdict, new_verdict=new.verdict,
                               old_score=old.orve_score, new_score=new.orve_score)
                    .first()
                )
                if existing:
                    continue

                summary = f"{new.company_name or ticker} moved from {old.verdict} to {new.verdict}"
                if mover:
                    summary += f" — {mover.capitalize()} pillar dropped {abs(old.pillars.get(mover, 0) - new.pillars.get(mover, 0)):.0f} pts"
                detail = json.dumps({
                    "summary": summary,
                    "pillar_diffs": diffs,
                    "biggest_mover": mover,
                    "old_pillars": old.pillars,
                    "new_pillars": new.pillars,
                })

                session.add(OrveScoreAlert(
                    ticker=ticker,
                    company_name=new.company_name,
                    kind="verdict_flip",
                    old_score=old.orve_score,
                    new_score=new.orve_score,
                    old_verdict=old.verdict,
                    new_verdict=new.verdict,
                    detail=detail,
                ))
                created += 1
                continue

            # Score move (only if no verdict flip)
            if old.orve_score is not None and new.orve_score is not None:
                score_diff = abs(new.orve_score - old.orve_score)
                if score_diff >= 8:
                    # Idempotency: dedupe on the transition (old+new score),
                    # regardless of seen — same reasoning as verdict flips above.
                    existing = (
                        session.query(OrveScoreAlert)
                        .filter_by(ticker=ticker, kind="score_move",
                                   old_score=old.orve_score, new_score=new.orve_score)
                        .first()
                    )
                    if existing:
                        continue

                    direction = "improved" if new.orve_score > old.orve_score else "declined"
                    summary = f"{new.company_name or ticker} ORVE score {direction} from {old.orve_score:.0f} to {new.orve_score:.0f} ({score_diff:.0f} pts)"
                    if mover:
                        summary += f" — {mover.capitalize()} pillar moved most"
                    detail = json.dumps({
                        "summary": summary,
                        "pillar_diffs": diffs,
                        "biggest_mover": mover,
                        "old_pillars": old.pillars,
                        "new_pillars": new.pillars,
                    })

                    session.add(OrveScoreAlert(
                        ticker=ticker,
                        company_name=new.company_name,
                        kind="score_move",
                        old_score=old.orve_score,
                        new_score=new.orve_score,
                        old_verdict=old.verdict,
                        new_verdict=new.verdict,
                        detail=detail,
                    ))
                    created += 1

        if created:
            session.commit()
            logger.info("Created %d ORVE score change alerts", created)
    except Exception as exc:
        logger.warning("detect_score_changes error: %s", exc)
        try:
            session.rollback()
        except Exception:
            pass

    return created
