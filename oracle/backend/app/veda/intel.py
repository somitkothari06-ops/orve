"""Bucket A features: sector-relative valuation, historical valuation bands,
watchlist alert flags. All use existing data (ranking snapshots, yfinance) with
no new scraping infrastructure."""

import logging
from datetime import datetime, timezone
from dataclasses import dataclass, asdict

from app.data import store

from app.db.session import get_session
from app.db.models import VedaRankingSnapshot

logger = logging.getLogger(__name__)


# ─── A5: Sector-relative valuation ──────────────────────────────────────

@dataclass
class SectorRelativeValuation:
    ticker: str
    company_name: str
    sector: str
    trailing_pe: float | None
    sector_median_pe: float | None
    pe_vs_sector: str  # "below" / "at" / "above" / "n_a"
    pe_vs_sector_pct: float | None  # +50 means 50% above sector median
    sector_pe_stocks: int  # how many stocks in sector PE calculation


def sector_relative_valuations(run_id: str | None = None) -> list[dict]:
    """For every ranked stock with a trailing PE, compute how it compares
    to its sector's median PE. Returns a sorted list."""
    session = get_session()
    try:
        if run_id is None:
            latest = session.query(VedaRankingSnapshot.run_id).order_by(
                VedaRankingSnapshot.analyzed_at.desc()).first()
            if latest is None:
                return []
            run_id = latest[0]

        rows = session.query(VedaRankingSnapshot).filter_by(run_id=run_id).all()

        # Extract ticker -> (sector, pe)
        stock_data: list[dict] = []
        for r in rows:
            if r.is_error or not r.raw_analysis:
                continue
            pe = (r.raw_analysis.get("fundamentals") or {}).get("trailing_pe")
            sector = r.sector or "Unknown"
            stock_data.append({
                "ticker": r.ticker,
                "company_name": r.company_name or r.ticker,
                "sector": sector,
                "trailing_pe": pe,
            })

        # Compute sector median PE (only positive PE stocks)
        sector_pes: dict[str, list[float]] = {}
        for s in stock_data:
            pe = s["trailing_pe"]
            if pe is not None and pe > 0:
                sector_pes.setdefault(s["sector"], []).append(pe)

        sector_medians: dict[str, float] = {}
        for sec, pes in sector_pes.items():
            sorted_pes = sorted(pes)
            n = len(sorted_pes)
            median = sorted_pes[n // 2] if n % 2 == 1 else (sorted_pes[n // 2 - 1] + sorted_pes[n // 2]) / 2
            sector_medians[sec] = round(median, 1)

        results = []
        for s in stock_data:
            sec = s["sector"]
            pe = s["trailing_pe"]
            med = sector_medians.get(sec)
            if pe is not None and pe > 0 and med is not None and med > 0:
                vs_pct = round((pe - med) / med * 100, 1)
                if vs_pct < -5:
                    flag = "below"
                elif vs_pct > 5:
                    flag = "above"
                else:
                    flag = "at"
            else:
                vs_pct = None
                flag = "n_a"

            results.append({
                "ticker": s["ticker"],
                "company_name": s["company_name"],
                "sector": sec,
                "trailing_pe": pe,
                "sector_median_pe": med,
                "pe_vs_sector": flag,
                "pe_vs_sector_pct": vs_pct,
                "sector_pe_stocks": len(sector_pes.get(sec, [])),
            })

        results.sort(key=lambda x: abs(x["pe_vs_sector_pct"] or 0), reverse=True)
        return results
    finally:
        session.close()


# ─── A9: Historical valuation bands ─────────────────────────────────────

@dataclass
class ValuationBand:
    period: str  # "1y", "3y", "5y"
    pe_min: float | None
    pe_max: float | None
    pe_median: float | None
    pe_current: float | None
    pb_min: float | None
    pb_max: float | None
    pb_median: float | None
    pb_current: float | None
    current_price: float | None
    n_observations: int


def _compute_bands(ticker: str, period: str, years: int) -> dict:
    """Compute PE and PB bands over N years using yfinance data."""
    # Lazily fetch and memoise .info so multiple accesses below make at most one
    # network call — mirrors the single vendor ticker object's cached .info,
    # while keeping each access inside its original try/except (fetch errors
    # stay local, exactly as before).
    _info_memo: dict = {}
    def _stock_info() -> dict:
        if "v" not in _info_memo:
            _info_memo["v"] = store.ticker_info(ticker, use_session=False) or {}
        return _info_memo["v"]

    try:
        # 5y of weekly data gives ~260 observations
        hist = store.price_history(ticker, f"{max(years, 1)}y", use_session=False)
        if hist.empty:
            return {"period": period, "n_observations": 0}

        # Get the most recent annual EPS and BVPS from financials
        eps = None
        bvps = None
        try:
            fin = store.ticker_financials(ticker, use_session=False)
            bs = store.ticker_balance_sheet(ticker, use_session=False)
            if fin is not None and not fin.empty:
                ni = fin.loc["Net Income"] if "Net Income" in fin.index else None
                # Try alternative names
                if ni is None:
                    for name in ["NetIncome", "Net Income Common Stockholders"]:
                        if name in fin.index:
                            ni = fin.loc[name]
                            break
                if ni is not None and len(ni) > 0:
                    ni_val = ni.iloc[0]
                    shares = None
                    for name in ["Diluted Average Shares", "Basic Average Shares", "Shares Outstanding"]:
                        if name in fin.index:
                            shares = fin.loc[name].iloc[0] if len(fin.loc[name]) > 0 else None
                            break
                    if shares is None:
                        # Try from info
                        info = _stock_info()
                        shares = info.get("sharesOutstanding")
                    if shares and shares > 0 and ni_val is not None:
                        eps = ni_val / shares
        except Exception:
            pass

        try:
            if bs is not None and not bs.empty:
                bv = None
                for name in ["Total Equity Gross Minority Interest", "Stockholders Equity", "Book Value", "Total Stockholders Equity"]:
                    if name in bs.index:
                        bv = bs.loc[name].iloc[0] if len(bs.loc[name]) > 0 else None
                        break
                if bv is not None:
                    _si = _stock_info()
                    shares = _si.get("sharesOutstanding") if _si else None
                    if shares and shares > 0:
                        bvps = bv / shares
        except Exception:
            pass

        if eps is None or eps <= 0:
            # Fallback: use trailing PE from info
            try:
                info = _stock_info()
                pe = info.get("trailingPE")
                price = info.get("currentPrice") or info.get("regularMarketPrice")
                if pe and price and pe > 0:
                    eps = price / pe
            except Exception:
                pass

        # Compute bands
        closes = hist["Close"].dropna()
        n = len(closes)

        pe_values = []
        pb_values = []
        current_price = float(closes.iloc[-1]) if len(closes) > 0 else None

        if eps and eps > 0:
            pe_values = [float(c / eps) for c in closes if c > 0]

        if bvps and bvps > 0:
            pb_values = [float(c / bvps) for c in closes if c > 0]

        def stats(vals):
            if not vals:
                return None, None, None
            s = sorted(vals)
            nv = len(s)
            med = s[nv // 2] if nv % 2 == 1 else (s[nv // 2 - 1] + s[nv // 2]) / 2
            return round(min(s), 2), round(max(s), 2), round(med, 2)

        pe_min, pe_max, pe_med = stats(pe_values)
        pb_min, pb_max, pb_med = stats(pb_values)
        pe_curr = round(current_price / eps, 2) if current_price and eps and eps > 0 else None
        pb_curr = round(current_price / bvps, 2) if current_price and bvps and bvps > 0 else None

        return {
            "period": period,
            "pe_min": pe_min, "pe_max": pe_max, "pe_median": pe_med, "pe_current": pe_curr,
            "pb_min": pb_min, "pb_max": pb_max, "pb_median": pb_med, "pb_current": pb_curr,
            "current_price": current_price,
            "n_observations": n,
        }
    except Exception as exc:
        logger.warning("valuation_bands(%s): %s", ticker, exc)
        return {"period": period, "n_observations": 0, "error": str(exc)}


def valuation_bands(ticker: str) -> dict:
    """5-year PE/PB bands for a ticker."""
    bands_5y = _compute_bands(ticker, "5y", 5)
    bands_3y = _compute_bands(ticker, "3y", 3) if bands_5y.get("n_observations", 0) > 0 else {"period": "3y", "n_observations": 0}
    bands_1y = _compute_bands(ticker, "1y", 1) if bands_5y.get("n_observations", 0) > 0 else {"period": "1y", "n_observations": 0}
    return {"ticker": ticker, "bands_5y": bands_5y, "bands_3y": bands_3y, "bands_1y": bands_1y}


# ─── A6: Watchlist alert flags ──────────────────────────────────────────

@dataclass
class AlertFlag:
    ticker: str
    company_name: str
    alert_type: str  # "mos_crossed", "rotation_trigger", "upside_drop", "upside_jump", "new_bearish", "new_bullish"
    detail: str
    old_value: float | str | None
    new_value: float | str | None


def watchlist_alerts(current_run_id: str | None = None) -> list[dict]:
    """Compare the latest two ranking runs and surface what changed."""
    session = get_session()
    try:
        # Find the two most recent run_ids (PostgreSQL-safe: group instead of DISTINCT + ORDER BY)
        from sqlalchemy import func
        run_ids = [
            row[0] for row in session.query(VedaRankingSnapshot.run_id)
            .group_by(VedaRankingSnapshot.run_id)
            .order_by(func.max(VedaRankingSnapshot.analyzed_at).desc())
            .limit(2).all()
        ]
        if len(run_ids) < 2:
            return []

        newer_rid = run_ids[0]
        older_rid = run_ids[1]

        def load_run(rid):
            rows = session.query(VedaRankingSnapshot).filter_by(run_id=rid).all()
            by_ticker: dict[str, dict] = {}
            for r in rows:
                by_ticker[r.ticker] = {
                    "ticker": r.ticker,
                    "company_name": r.company_name or r.ticker,
                    "upside_pct": r.upside_pct,
                    "mos_flag": bool(r.mos_flag),
                    "signal_score": r.signal_score,
                    "current_price": r.current_price,
                    "fair_value_base": r.fair_value_base,
                }
            return by_ticker

        older = load_run(older_rid)
        newer = load_run(newer_rid)

        alerts: list[dict] = []

        for ticker, n in newer.items():
            o = older.get(ticker)
            if o is None:
                continue  # new stock, not an alert

            cn = n.get("company_name", ticker)

            # MoS crossed
            if n.get("mos_flag") and not o.get("mos_flag"):
                alerts.append({
                    "ticker": ticker, "company_name": cn,
                    "alert_type": "mos_crossed",
                    "detail": "Margin of safety crossed 40% threshold",
                    "old_value": None, "new_value": None,
                })

            # Upside change > 15pp
            old_up = o.get("upside_pct")
            new_up = n.get("upside_pct")
            if old_up is not None and new_up is not None:
                delta = new_up - old_up
                if delta > 15:
                    alerts.append({
                        "ticker": ticker, "company_name": cn,
                        "alert_type": "upside_jump",
                        "detail": f"Upside jumped {delta:+.1f}pp (was {old_up:.1f}%, now {new_up:.1f}%)",
                        "old_value": round(old_up, 1), "new_value": round(new_up, 1),
                    })
                elif delta < -15:
                    alerts.append({
                        "ticker": ticker, "company_name": cn,
                        "alert_type": "upside_drop",
                        "detail": f"Upside dropped {delta:+.1f}pp (was {old_up:.1f}%, now {new_up:.1f}%)",
                        "old_value": round(old_up, 1), "new_value": round(new_up, 1),
                    })

            # Signal change
            old_sig = o.get("signal_score")
            new_sig = n.get("signal_score")
            if old_sig and new_sig and old_sig != new_sig:
                if new_sig == "bearish":
                    alerts.append({
                        "ticker": ticker, "company_name": cn,
                        "alert_type": "new_bearish",
                        "detail": f"Signal turned bearish ({old_sig} → {new_sig})",
                        "old_value": old_sig, "new_value": new_sig,
                    })
                elif new_sig == "bullish" and old_sig == "bearish":
                    alerts.append({
                        "ticker": ticker, "company_name": cn,
                        "alert_type": "new_bullish",
                        "detail": f"Signal improved to bullish ({old_sig} → {new_sig})",
                        "old_value": old_sig, "new_value": new_sig,
                    })

        alerts.sort(key=lambda a: (
            {"mos_crossed": 0, "new_bearish": 1, "upside_drop": 2, "upside_jump": 3, "new_bullish": 4}.get(a["alert_type"], 5)
        ))
        return alerts
    finally:
        session.close()
