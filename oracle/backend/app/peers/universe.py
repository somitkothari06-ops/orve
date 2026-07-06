"""NSE Universe Cache — fully automatic peer discovery.

How it works (nobody ever needs to do anything):
1. On first app startup, `ensure_universe_ready()` kicks off a background build.
   It downloads the full NSE listed equities CSV (~2000 stocks), filters to
   equity series only, converts to yfinance tickers (symbol + ".NS"), then
   batch-fetches sector/industry for each one. Takes ~15-20 min for the full
   universe, but the app is usable immediately — curated fallback handles peers
   while the build runs.
2. New IPOs: NSE updates EQUITY_L.csv daily. On the next weekly refresh, any
   new listing that yfinance has sector data for gets added automatically.
3. Delistings: yfinance returns no name/price for a delisted stock — it's
   silently skipped and doesn't appear in any peer group.
4. Sector reclassifications: yfinance sometimes reclassifies a stock's sector.
   Weekly refresh picks this up — next rebuild writes the new sector/industry.
5. Nobody touches any code. Ever.

Cache table: `PeerUniverse` in oracle.db
  ticker | sector | industry | market_cap | last_updated

Peer lookup flow:
  1. get_peers_from_universe() → SQLite query, <1ms, returns matching tickers
  2. engine.py fetches live metrics for those tickers in parallel (~4s for 15)
  3. Done.
"""
from __future__ import annotations

import csv
import io
import logging
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests
from sqlalchemy import Column, DateTime, Float, String, text
from sqlalchemy.orm import Session

from app.data import store
from app.db.models import Base
from app.db.session import SessionLocal, engine, init_db

logger = logging.getLogger(__name__)

# ─── ORM model ────────────────────────────────────────────────────────────────

class PeerUniverse(Base):
    """One row per NSE-listed stock we know about.

    Populated once on startup, refreshed weekly in the background.
    sector/industry come directly from yfinance — same values used when
    classifying the subject stock, so the matching is always consistent.
    """
    __tablename__ = "peer_universe"

    ticker       = Column(String, primary_key=True)
    sector       = Column(String, nullable=True, index=True)
    industry     = Column(String, nullable=True, index=True)
    market_cap   = Column(Float, nullable=True)
    last_updated = Column(DateTime(timezone=True), nullable=True)


# ─── NSE listed equities — fully automatic, no hardcoding ─────────────────────

NSE_EQUITY_LIST_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
NSE_HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

# Market cap floor: only index stocks worth comparing (skip micro-caps < ₹500 Cr).
# Prevents the universe from exploding to 2000 stocks and taking hours to build.
# ₹500 Cr = 5,000,000,000 (in rupees; yfinance returns INR for NSE stocks).
MIN_MARKET_CAP = 5_000_000_000


def _fetch_nse_tickers() -> list[str]:
    """Download the full NSE equity list and return yfinance-format tickers.

    NSE publishes EQUITY_L.csv daily with every listed equity.
    We convert NSE symbols → yfinance tickers by appending '.NS'.
    Only EQ series (regular equity) is included — excludes SME, BE, BL etc.
    """
    try:
        r = requests.get(NSE_EQUITY_LIST_URL, headers=NSE_HEADERS, timeout=20)
        r.raise_for_status()
        reader = csv.DictReader(io.StringIO(r.text))
        tickers = []
        for row in reader:
            symbol = row.get("SYMBOL", "").strip()
            series = row.get(" SERIES", row.get("SERIES", "")).strip()
            if symbol and series == "EQ":
                tickers.append(f"{symbol}.NS")
        logger.info("NSE EQUITY_L.csv: %d EQ-series tickers fetched.", len(tickers))
        return tickers
    except Exception as e:
        logger.warning("Could not fetch NSE equity list: %s — using cached tickers.", e)
        return []


# ─── Cache operations ─────────────────────────────────────────────────────────

def _fetch_ticker_meta(ticker: str) -> dict | None:
    """Return {ticker, sector, industry, market_cap} or None on failure/micro-cap."""
    try:
        info = store.ticker_info(ticker, use_session=False)
        name = info.get("shortName") or info.get("longName")
        mcap = info.get("marketCap")
        if not name or not mcap:
            return None
        # Skip micro-caps — they're too illiquid to be useful peers
        if mcap < MIN_MARKET_CAP:
            return None
        return {
            "ticker":     ticker,
            "sector":     info.get("sector"),
            "industry":   info.get("industry"),
            "market_cap": mcap,
        }
    except Exception:
        return None


def _build_universe(session: Session) -> None:
    """Download the full NSE equity list, fetch sector/industry for each, cache it.

    Flow:
    1. GET archives.nseindia.com/content/equities/EQUITY_L.csv → all NSE EQ symbols
    2. Convert to yfinance tickers (append .NS)
    3. Parallel-fetch info for each (10 workers); skip micro-caps and failures
    4. Write to SQLite peer_universe table

    Runs once on first startup (~15-20 min for ~1800 valid EQ stocks) then weekly.
    App is fully usable the whole time — curated fallback handles peers until done.
    """
    tickers = _fetch_nse_tickers()
    if not tickers:
        # NSE CSV unavailable — nothing to do, curated map handles it
        logger.warning("NSE equity list unavailable; skipping universe build this cycle.")
        return

    logger.info("Building peer universe for %d NSE-listed stocks…", len(tickers))
    now = datetime.now(timezone.utc)
    updated = 0

    # 3 workers + 0.3s pause between 30-stock batches keeps yfinance happy
    # and leaves rate-limit headroom for concurrent user API calls.
    # Full 2082-stock build takes ~25 min — invisible to the user.
    import time as _time
    BATCH_SIZE = 30
    for i in range(0, len(tickers), BATCH_SIZE):
        batch = tickers[i:i + BATCH_SIZE]
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = {pool.submit(_fetch_ticker_meta, t): t for t in batch}
            for future in as_completed(futures):
                meta = future.result()
                if meta is None:
                    continue
                row = session.get(PeerUniverse, meta["ticker"])
                if row is None:
                    row = PeerUniverse(ticker=meta["ticker"])
                    session.add(row)
                row.sector       = meta["sector"]
                row.industry     = meta["industry"]
                row.market_cap   = meta["market_cap"]
                row.last_updated = now
                updated += 1
        session.commit()
        if i % 300 == 0 and i > 0:
            logger.info("Universe build: %d/%d processed, %d indexed…", i, len(tickers), updated)
        _time.sleep(0.3)  # gentle pause — don't saturate yfinance

    logger.info("Peer universe build complete: %d stocks indexed.", updated)


def _universe_needs_rebuild(session: Session) -> bool:
    """True if cache is empty or newest row is older than 7 days."""
    result = session.execute(
        text("SELECT COUNT(*), MAX(last_updated) FROM peer_universe")
    ).fetchone()
    count, last_updated_str = result
    if count == 0:
        return True
    if last_updated_str is None:
        return True
    try:
        if isinstance(last_updated_str, str):
            # Strip timezone suffix if present, then treat as UTC
            clean = last_updated_str.replace("Z", "").split("+")[0].strip()
            last_updated = datetime.fromisoformat(clean)
        else:
            last_updated = last_updated_str
        # Compare both as naive UTC
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        if last_updated.tzinfo is not None:
            last_updated = last_updated.replace(tzinfo=None)
        age_days = (now - last_updated).days
        return age_days >= 7
    except Exception as e:
        logger.warning("Could not parse last_updated '%s': %s — skipping rebuild", last_updated_str, e)
        return False  # Safe default: don't rebuild if we can't parse the date


_build_lock = threading.Lock()
_build_running = False


def ensure_universe_ready() -> None:
    """Called once on app startup. Starts a background build only if needed.

    Guards:
    - Only runs if cache is empty or >7 days old (fixes timezone parse bug).
    - Only one build thread ever runs (lock prevents double-start on hot-reload).
    - Does NOT run if a build is already in progress.
    """
    global _build_running
    PeerUniverse.__table__.create(engine, checkfirst=True)

    session = SessionLocal()
    try:
        needs_rebuild = _universe_needs_rebuild(session)
    finally:
        session.close()

    if not needs_rebuild:
        logger.info("Peer universe cache is fresh — skipping build.")
        return

    with _build_lock:
        if _build_running:
            logger.info("Peer universe build already in progress — skipping.")
            return
        _build_running = True

    def _bg():
        global _build_running
        db = SessionLocal()
        try:
            _build_universe(db)
        except Exception as e:
            logger.error("Universe build failed: %s", e)
        finally:
            db.close()
            _build_running = False

    t = threading.Thread(target=_bg, daemon=True, name="universe-builder")
    t.start()
    logger.info("Peer universe build started in background.")


def get_universe_status() -> dict:
    """Return cache stats — surfaced in the API for debugging."""
    PeerUniverse.__table__.create(engine, checkfirst=True)
    session = SessionLocal()
    try:
        result = session.execute(
            text("SELECT COUNT(*), MAX(last_updated) FROM peer_universe")
        ).fetchone()
        count, last_updated = result
        sectors = session.execute(
            text("SELECT sector, COUNT(*) as n FROM peer_universe WHERE sector IS NOT NULL GROUP BY sector ORDER BY n DESC")
        ).fetchall()
        return {
            "total_stocks": count,
            "last_updated": str(last_updated) if last_updated else None,
            "by_sector": {row[0]: row[1] for row in sectors},
        }
    finally:
        session.close()


# ─── Peer lookup ───────────────────────────────────────────────────────────────

def get_peers_from_universe(
    sector: str,
    industry: str,
    subject_ticker: str,
) -> list[str]:
    """Return tickers from the universe matching sector + industry.

    Matching strategy (in order):
    1. Exact sector + exact industry → tightest, most relevant
    2. Exact sector only (if step 1 returns < 3) → broader fallback
    3. Returns empty list if universe not built yet (caller uses curated fallback)
    """
    if not sector:
        return []

    PeerUniverse.__table__.create(engine, checkfirst=True)
    session = SessionLocal()
    subject_base = subject_ticker.split(".")[0].upper()

    try:
        # Step 1: same sector + same industry
        rows = session.execute(
            text("""
                SELECT ticker FROM peer_universe
                WHERE sector = :sector
                  AND industry = :industry
                  AND ticker != :ticker
                ORDER BY market_cap DESC NULLS LAST
            """),
            {"sector": sector, "industry": industry, "ticker": subject_ticker},
        ).fetchall()
        tickers = [r[0] for r in rows if r[0].split(".")[0].upper() != subject_base]

        # Step 2: if too few, widen to full sector
        if len(tickers) < 3:
            rows = session.execute(
                text("""
                    SELECT ticker FROM peer_universe
                    WHERE sector = :sector
                      AND ticker != :ticker
                    ORDER BY market_cap DESC NULLS LAST
                """),
                {"sector": sector, "ticker": subject_ticker},
            ).fetchall()
            tickers = [r[0] for r in rows if r[0].split(".")[0].upper() != subject_base]

        return tickers
    finally:
        session.close()
