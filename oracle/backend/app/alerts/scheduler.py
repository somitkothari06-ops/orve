"""Price alert scheduler — runs inside the FastAPI process via APScheduler.

Every 60 seconds it:
  1. Loads all untriggered alerts from the DB
  2. Fetches the current price for each unique ticker (batched via get_quote)
  3. Checks each alert's direction/target against the live price
  4. Marks triggered alerts with triggered_at + triggered_price
  5. Deletes alerts that have been triggered AND seen for > 7 days

Also runs EOD report generation at 4pm IST and EOW at Friday 5pm IST.

Why in-process (not a separate worker)?
  ORVE is a single-machine app. APScheduler's BackgroundScheduler runs a
  daemon thread — zero extra infra, zero IPC. If the server restarts, the
  scheduler restarts with it and picks up any untriggered alerts from the DB.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler  # type: ignore

from app.db.models import PriceAlert, VedaRankingSnapshot, VedaPortfolioHolding, VedaStoredReport
from app.db.session import get_session

logger = logging.getLogger("orve.alerts")

_scheduler: BackgroundScheduler | None = None


def _check_alerts() -> None:
    session = get_session()
    try:
        pending = session.query(PriceAlert).filter(PriceAlert.triggered_at.is_(None)).all()
        if not pending:
            return

        from app.api.quote import get_quote

        tickers = list({a.ticker for a in pending})
        prices: dict[str, float | None] = {}
        for ticker in tickers:
            try:
                q = get_quote(ticker)
                prices[ticker] = q.get("price") if not q.get("fetch_failed") else None
            except Exception:
                prices[ticker] = None

        now = datetime.now(timezone.utc)
        fired = 0
        for alert in pending:
            price = prices.get(alert.ticker)
            if price is None:
                continue
            hit = (
                (alert.direction == "above" and price >= alert.target_price) or
                (alert.direction == "below" and price <= alert.target_price)
            )
            if hit:
                alert.triggered_at = now
                alert.triggered_price = price
                fired += 1

        cutoff = now - timedelta(days=7)
        session.query(PriceAlert).filter(
            PriceAlert.triggered_at.isnot(None),
            PriceAlert.seen.is_(True),
            PriceAlert.triggered_at < cutoff,
        ).delete()

        session.commit()
        if fired:
            logger.info("Price alerts fired: %d", fired)
    except Exception as exc:
        logger.warning("Alert check error: %s", exc)
        session.rollback()
    finally:
        session.close()


def _check_score_alerts() -> None:
    session = get_session()
    try:
        from app.intelligence.tracking import detect_score_changes
        n = detect_score_changes(session)
        if n:
            logger.info("ORVE score alerts created: %d", n)
    except Exception as exc:
        logger.warning("Score alert check error: %s", exc)
    finally:
        session.close()


def _generate_and_store_report(report_type: str) -> None:
    """Generate an EOD/EOW/Macro report and store it in VedaStoredReport."""
    session = get_session()
    try:
        from app.veda.reporting import build_eod_report, build_eow_report, build_macro_report

        # Operator-level stored report — scope to the default portfolio so it
        # never aggregates multiple real users' holdings (BUG-030).
        holdings = session.query(VedaPortfolioHolding).filter_by(user_id="default").all()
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
                "ticker": h.ticker,
                "company_name": h.ticker,
                "current_value": value,
                "cost_basis": cost,
            })

        if report_type == "macro":
            report = build_macro_report()
        elif report_type == "eow":
            report = build_eow_report(
                portfolio_holdings,
                [{"ticker": s.ticker, "upside_pct": s.upside_pct, "current_price": s.current_price} for s in snapshots],
            )
        else:
            report = build_eod_report(
                portfolio_holdings,
                [{"ticker": s.ticker, "upside_pct": s.upside_pct, "current_price": s.current_price} for s in snapshots],
            )

        stored = VedaStoredReport(
            report_type=report_type,
            generated_at=datetime.now(timezone.utc),
            content=report.to_dict(),
            period_start=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        )
        session.add(stored)
        session.commit()
        logger.info("Stored %s report", report_type)
    except Exception as exc:
        logger.warning("Report generation failed (%s): %s", report_type, exc)
    finally:
        session.close()


def _rescore_earnings_results() -> None:
    """Daily job: check NSE event calendar for result announcements for tracked tickers.
    When results are found, re-run analysis and fire an alert if score changed materially."""
    from app.db.models import OrveScoreSnapshot
    session = get_session()
    try:
        from app.data.nse_events import get_earnings_calendar
        cal = get_earnings_calendar()
        events = cal.get("events", [])
        # Only re-score tickers whose results were announced today or yesterday
        from datetime import date, timedelta
        today = date.today().isoformat()
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        recent = [e for e in events if e["event_date"] in (today, yesterday) and e["is_tracked"]]
        if not recent:
            return
        from app.api.routes import _run_analysis
        for event in recent[:5]:  # cap to 5 per run to avoid overload
            ticker_bare = event["symbol"]
            # Find the full ticker (with .NS suffix) from snapshots
            snap = session.query(OrveScoreSnapshot).filter(
                OrveScoreSnapshot.ticker.like(f"{ticker_bare}%")
            ).order_by(OrveScoreSnapshot.snapshot_date.desc()).first()
            if not snap:
                continue
            try:
                logger.info("Re-scoring %s after results announcement", snap.ticker)
                _run_analysis(snap.ticker, session=session)
            except Exception as e:
                logger.warning("Re-score failed for %s: %s", snap.ticker, e)
    except Exception as exc:
        logger.warning("earnings rescore job error: %s", exc)
    finally:
        session.close()


def _run_top_picks_batch() -> None:
    """Nightly: quality-gate -> score the analysed universe -> store ranked pick
    cards so the Top Picks tab is instant. Heavy (one analysis per ticker), so
    it's capped and runs after the daily ingest. Best-effort — never raises."""
    try:
        from app.api.routes import _run_analysis
        from app.api.schemas import WeightsInput
        from app.db.models import OrveScoreSnapshot, VedaStoredReport
        from app.intelligence.top_picks import run_batch
        from app.veda.quality_gate import run_quality_gate

        session = get_session()
        try:
            universe = [t[0] for t in session.query(OrveScoreSnapshot.ticker).distinct()][:80]
        finally:
            session.close()
        if not universe:
            logger.info("Top Picks batch skipped — no analysed universe yet")
            return

        def _quality(t):
            try:
                return run_quality_gate(t).passed
            except Exception:
                return True

        result = run_batch(universe, lambda t: _run_analysis(t, WeightsInput()), _quality, top_n=25)
        session = get_session()
        try:
            session.add(VedaStoredReport(report_type="top_picks", content=result))
            session.commit()
        finally:
            session.close()
        logger.info("Top Picks batch stored: %s picks from %s considered",
                    result.get("scored"), result.get("considered"))
    except Exception as exc:
        logger.warning("Top Picks batch error: %s", exc)


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        try:
            if _scheduler.running:
                return
        except Exception:
            pass
    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(_check_alerts, "interval", seconds=60, id="price_alerts", max_instances=1)
    _scheduler.add_job(_rescore_earnings_results, "cron", hour=9, minute=0, id="earnings_rescore", max_instances=1)
    _scheduler.add_job(_check_score_alerts, "interval", minutes=30,
                       id="orve_score_alerts", max_instances=1)
    # EOD at 4pm IST = 10:30 UTC
    _scheduler.add_job(_generate_and_store_report, "cron", hour=10, minute=30, args=("eod",),
                       id="eod_report", max_instances=1)
    # EOW at Friday 5pm IST = 11:30 UTC
    _scheduler.add_job(_generate_and_store_report, "cron", day_of_week="fri", hour=11, minute=30,
                       args=("eow",), id="eow_report", max_instances=1)
    # Nightly Top Picks batch at ~11pm IST = 17:30 UTC, after the daily ingest.
    _scheduler.add_job(_run_top_picks_batch, "cron", hour=17, minute=30,
                       id="top_picks_batch", max_instances=1, misfire_grace_time=3600)
    _scheduler.start()
    logger.info("Price alert scheduler started (60s interval, EOD/EOW + nightly Top Picks cron)")


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
