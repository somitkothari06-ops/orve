import logging
from dataclasses import asdict
from datetime import date, datetime, timezone

import pandas as pd

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import require_user

# Multi-user isolation (BUG-030): every per-user table is keyed by this id,
# which the frontend passes (a UUID stored in localStorage). "default" is the
# legacy single-user bucket that pre-migration rows fall into.
DEFAULT_USER_ID = "default"
from pydantic import BaseModel

from app.api.schemas import AnalyzeRequest, ManualEntryRequest, NarrativeRequest, ValuationRequest, WeightsInput
from app.data.dataset import ingest_from_yfinance
from app.data.fetch import fetch_stock_data, fx_rate_to_price_currency, latest_price
from app.data.manual_entry import (
    ManualEntryInput,
    apply_manual_overrides,
    build_manual_datum,
    known_field,
    valuation_overrides,
)
from app.data.manual_entry_store import delete_manual_datum, load_manual_data, save_manual_datum
from app.data.screener import merge_screener_data, scrape_screener, get_shareholding_pattern
from app.api.quote import get_quote
from app.data.ticker_search import search_tickers
from app.db.models import (
    DossierSnapshot,
    StockSnapshot,
    ValuationAssumptionSet,
    ValuationSettings,
)
from app.db.session import get_session
from app.valuation.orchestrate import build_workbench
from app.valuation.smart_defaults import get_smart_defaults
from app.valuation.workbench import CODE_VERSION, reproducibility_snapshot
from app.narrative.generate import generate_narrative, generate_valuation_narrative, generate_macro_narrative, generate_business_summary, LLM_MODEL as _LLM_MODEL
from app.narrative.guard import verify_narrative_numbers
from app.macro.context import build_macro_context
from app.peers.engine import build_peer_comparison
from app.earnings.tracker import build_earnings_tracker

from app.technicals.indicators import compute_indicators, latest_signals
from app.technicals.liquidity import assess_liquidity
from app.technicals.volatility_cone import build_volatility_cone
from app.valuation.blend import BlendWeights, blend_valuation
from app.valuation.build import build_dcf_assumptions, build_multiples_snapshot
from app.valuation.dcf import run_dcf_scenarios
from app.valuation.scenario_view import build_scenario_view
from app.valuation.router import Archetype, classify, ROUTER_MAP
from app.technicals.calibration import calibration_summary, log_cone_observations, resolve_due_observations

router = APIRouter()


@router.get("/data-status")
def data_status():
    """Market-data freshness + provenance for the global banner.

    `official` is True once prices are served from our own ingested NSE bhavcopy
    (ORVE_PRICES_FROM_DB=1) — the trust signal that the numbers come straight
    from the exchange, not a third-party feed.
    """
    import os
    from app.data import store
    try:
        last = store.last_ingested_date()
    except Exception:  # noqa: BLE001 — never 500 the banner
        last = None
    official = os.getenv("ORVE_PRICES_FROM_DB") == "1"
    return {
        "last_ingested_date": last,
        "official": official,
        "source": "NSE official close" if official else "Live market feed",
    }


from app.api.cache import cache, TTL_ANALYZE, TTL_PEERS, TTL_EARNINGS, TTL_MACRO, TTL_BIZ, TTL_HOLDING, TTL_QUOTE, TTL_BULK, TTL_OPTIONS
from app.data.bulk_deals import get_bulk_deals
from app.data.options import get_options_chain
from app.db.models import OrveScoreAlert, PriceAlert


def _raise_for_yf(exc: Exception) -> None:
    """Re-raise yfinance errors with the right HTTP status code.

    429 for rate-limit/auth — the frontend auto-retries these.
    404 for missing tickers.
    500 for everything else.
    """
    msg = str(exc)
    low = msg.lower()
    if "rate limit" in low or "too many requests" in low or "yfratelimiterror" in low or "401" in msg or "invalid crumb" in low:
        raise HTTPException(status_code=429, detail="Yahoo Finance is temporarily rate-limited. Please wait a moment and retry.") from exc
    if "no data found" in low or "no timezone found" in low or "possibly delisted" in low:
        raise HTTPException(status_code=404, detail="No data found for this ticker. It may be delisted or the symbol is incorrect.") from exc
    # Don't surface yfinance internals; log them server-side instead
    logger.error("yfinance error for analysis: %s", msg)
    raise HTTPException(status_code=500, detail="Data fetch failed. Please try again or check the ticker symbol.") from exc


def _fxv(value, fx: float):
    """Convert a financial-statement value from its native currency to price currency."""
    if value is None:
        return None
    return value * fx


@router.get("/search")
def search(q: str = ""):
    """Ticker autocomplete — type a company name, get real symbols back."""
    return {"results": search_tickers(q)}


def _bs_latest(balance_sheet: pd.DataFrame, *row_labels: str) -> float | None:
    """Most-recent value of the first matching balance-sheet row. yfinance's
    `info.totalCash` is frequently missing for Indian names (present for debt but
    not cash) — the balance sheet still carries it, so this is the fallback."""
    try:
        for label in row_labels:
            if label in balance_sheet.index:
                series = balance_sheet.loc[label].dropna()
                if len(series):
                    val = series.sort_index().iloc[-1]
                    return float(val) if val is not None else None
    except (KeyError, TypeError, IndexError, AttributeError):
        pass
    return None


def _cagr(financials: pd.DataFrame, row_label: str) -> float | None:
    """Compute compound annual growth rate from a yfinance financials row."""
    try:
        series = financials.loc[row_label].dropna()
        if len(series) < 2:
            return None
        vals = series.sort_index(ascending=True)
        first, last = vals.iloc[0], vals.iloc[-1]
        if first is None or last is None or first <= 0 or last <= 0:
            return None
        years = (vals.index[-1] - vals.index[0]).days / 365.25
        if years < 1:
            return None
        return (last / first) ** (1 / years) - 1
    except (KeyError, TypeError, IndexError):
        return None


def _run_analysis(ticker: str, weights: WeightsInput) -> dict:
    try:
        stock = fetch_stock_data(ticker)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        # yfinance failed. On Render this usually looks like a rate-limit (429),
        # but a genuinely invalid symbol would loop the frontend's 429 auto-retry
        # forever. For .NS/.BO, disambiguate via screener: if screener also can't
        # find the page, it's not a real ticker → 404, not 429.
        if ticker.upper().endswith((".NS", ".BO")):
            try:
                from app.data.screener import scrape_screener
                sr = scrape_screener(ticker)
                if sr.fetch_failed and "404" in (sr.fetch_failed_reason or ""):
                    raise HTTPException(
                        status_code=404,
                        detail="No data found for this ticker. It may be delisted or the symbol is incorrect.",
                    ) from exc
            except HTTPException:
                raise
            except Exception:
                pass
        _raise_for_yf(exc)

    # Some tickers (e.g. INFY.NS) report price in INR but P&L/balance-sheet
    # in USD. Fetch the conversion rate once and apply it to absolute figures.
    _fx = fx_rate_to_price_currency(stock)

    price = latest_price(stock)

    try:
        indicator_df = compute_indicators(stock.price_history)
        signals = latest_signals(indicator_df)
    except Exception as _ind_err:
        logger.warning("Indicator computation failed for %s: %s", ticker, _ind_err)
        indicator_df = stock.price_history.copy()
        signals = []

    # Fetch screener data for two purposes:
    # 1. DCF fallback: screener CFO/CFI series when yfinance cashflow is empty
    # 2. Multiples fallback: patch stock.info with trailingPE/bookValue/trailingEps
    #    from screener so multiples valuation works even when yfinance is rate-limited.
    #    This is critical for financial institutions where DCF is excluded — without
    #    screener-patched info, multiples also return null and the blend is fully empty.
    _screener_fin = None
    _screener_sr = None
    if ticker.upper().endswith((".NS", ".BO")):
        try:
            from app.data.screener import scrape_screener, build_yfinance_info_from_screener
            _sr = scrape_screener(ticker)
            # Stale cache entries may lack financials_raw — force live re-fetch
            if not _sr.fetch_failed and (_sr.financials_raw is None or _sr.fundamentals_raw is None):
                _sr = scrape_screener(ticker, use_cache=False)
            _screener_sr = _sr
            if not _sr.fetch_failed:
                if _sr.financials_raw:
                    _screener_fin = _sr.financials_raw
                if _sr.fundamentals_raw:
                    _screener_info = build_yfinance_info_from_screener(
                        _sr.fundamentals_raw, _sr.company_name, _sr.financials_raw
                    )
                    # Fill only missing fields — never overwrite live yfinance data
                    for _k, _v in _screener_info.items():
                        if _v is not None and not stock.info.get(_k):
                            stock.info[_k] = _v
        except Exception:
            pass

    try:
        dcf_assumptions = build_dcf_assumptions(
            stock,
            initial_growth_rate=weights.initial_growth_rate,
            terminal_growth_rate=weights.terminal_growth_rate,
            wacc=weights.wacc,
            projection_years=weights.projection_years,
            screener_financials=_screener_fin,
        )
        dcf_scenarios = run_dcf_scenarios(dcf_assumptions)
    except ValueError as _dcf_err:
        logger.warning("DCF skipped for %s: %s", stock.ticker, _dcf_err)
        dcf_assumptions = None
        dcf_scenarios = None
    multiples = build_multiples_snapshot(stock)

    # A financial institution's "free cash flow" doesn't mean what it means
    # for an industrial business — growing the loan book consumes cash, so
    # raw-FCF DCF produces a fabricated (often negative) value for a bank or
    # NBFC. The Phase 2 workbench already gates DCF off for these; this older
    # blended-snapshot pipeline must refuse the same way rather than present
    # a confident-looking wrong number (caught testing Tata Capital, an NBFC).
    # Derive is_loss_maker from actual financials: net income AND operating cash flow
    # A recently-profitable stock (Suzlon, Zomato) may have positive net income but
    # still be misclassified — only mark True if clearly negative on both dimensions
    _net_income = stock.info.get("netIncomeToCommon") or stock.info.get("netIncome")
    _op_cf = stock.info.get("operatingCashflow") or stock.info.get("freeCashflow")
    _trailing_eps = stock.info.get("trailingEps")
    _is_loss_maker = (
        (_net_income is not None and _net_income < 0) and
        (_trailing_eps is None or _trailing_eps < 0)
    )
    archetype, archetype_reason = classify(
        stock.info.get("sector"),
        stock.info.get("industry"),
        is_loss_maker=_is_loss_maker,
        ticker=stock.ticker,
    )
    is_financial_institution = archetype == Archetype.BANK
    dcf_excluded_reason = (
        "DCF excluded from the blend — financial institutions' cash flow doesn't reflect "
        "intrinsic value the way it does for an industrial business; use the Workbench tab "
        "for a P/B × RoE valuation instead."
        if is_financial_institution else None
    )
    blend_weights = (
        BlendWeights(dcf_weight=0.0, multiples_weight=1.0)
        if is_financial_institution
        else BlendWeights(dcf_weight=weights.dcf_weight, multiples_weight=weights.multiples_weight)
    )
    if dcf_scenarios is None:
        blend_weights = BlendWeights(dcf_weight=0.0, multiples_weight=1.0)
    blended = blend_valuation(dcf_scenarios, multiples, blend_weights, price)

    try:
        cone = build_volatility_cone(stock.price_history)
    except Exception as _cone_err:
        logger.warning("Volatility cone failed for %s: %s", ticker, _cone_err)
        cone = None

    try:
        liquidity = assess_liquidity(stock.price_history)
    except Exception as _liq_err:
        logger.warning("Liquidity assessment failed for %s: %s", ticker, _liq_err)
        from app.technicals.liquidity import LiquidityAssessment
        liquidity = LiquidityAssessment(reliable=False, avg_daily_traded_value=0.0, zero_volume_days=0, window_days=0, reason="Assessment unavailable")

    scenario_view = None if (is_financial_institution or dcf_scenarios is None) else build_scenario_view(dcf_scenarios)

    session = get_session()
    try:
        resolve_due_observations(session, stock.ticker, stock.price_history)
        if cone is not None:
            log_cone_observations(session, stock.ticker, cone, stock.price_history, date.today())
        calibration = calibration_summary(session, stock.ticker)
    except Exception as _cal_err:
        logger.warning("Calibration DB ops failed for %s: %s", ticker, _cal_err)
        from app.technicals.calibration import CalibrationSummary
        calibration = CalibrationSummary(has_enough_data=False, closed_observations=0, span_days=None, containment_1sigma_pct=None, containment_2sigma_pct=None, note="Calibration unavailable")
    finally:
        session.close()

    try:
        recent = indicator_df.tail(252).reset_index()
        recent["Date"] = recent["Date"].astype(str)
        chart_cols = ["Date", "Close"] + [c for c in ["sma_20", "sma_50", "sma_200", "bb_lower", "bb_mid", "bb_upper"] if c in recent.columns]
        price_chart = recent[chart_cols].to_dict(orient="records")
    except Exception as _chart_err:
        logger.warning("Price chart build failed for %s: %s", ticker, _chart_err)
        price_chart = []

    primary_method = ROUTER_MAP[archetype]["primary"]
    result = {
        "ticker": stock.ticker,
        "company_name": stock.info.get("longName", stock.ticker),
        "currency": stock.info.get("currency") or ("INR" if stock.ticker.upper().endswith((".NS", ".BO")) else None),
        "current_price": price,
        "archetype": archetype.value,
        "archetype_reason": archetype_reason,
        "primary_method": primary_method,
        "is_financial_institution": is_financial_institution,
        "dcf_excluded_reason": dcf_excluded_reason,
        "signals": [asdict(s) for s in signals],
        "price_chart": price_chart,
        "dcf": {
            "bear": asdict(dcf_scenarios.bear),
            "base": asdict(dcf_scenarios.base),
            "bull": asdict(dcf_scenarios.bull),
        } if dcf_scenarios else None,
        "multiples": asdict(multiples),
        "blended": asdict(blended),
        "volatility_cone": asdict(cone) if cone is not None else None,
        "liquidity": asdict(liquidity),
        "scenario_view": asdict(scenario_view) if scenario_view else None,
        "calibration": asdict(calibration),
        "fundamentals": {
            "trailing_pe": stock.info.get("trailingPE"),
            "trailing_eps": stock.info.get("trailingEps"),   # per-share → price ccy already
            "book_value": stock.info.get("bookValue"),        # per-share → price ccy already
            "market_cap": stock.info.get("marketCap"),        # price ccy already
            "shares_outstanding": stock.info.get("sharesOutstanding"),
            "total_debt": _fxv(stock.info.get("totalDebt"), _fx),
            # info.totalCash is often None for Indian tickers even when debt is
            # present — fall back to the balance-sheet cash line so cash-rich,
            # debt-free names (e.g. INFY) don't render as "net debt".
            "total_cash": _fxv(
                stock.info.get("totalCash")
                or _bs_latest(stock.balance_sheet,
                              "Cash And Cash Equivalents",
                              "Cash Cash Equivalents And Short Term Investments",
                              "Cash And Short Term Investments"),
                _fx,
            ),
            "ebitda": _fxv(stock.info.get("ebitda"), _fx),
            "return_on_equity": stock.info.get("returnOnEquity"),
            "debt_to_equity": stock.info.get("debtToEquity"),
            "earnings_growth": stock.info.get("earningsGrowth"),
            "revenue_cagr_3y": _cagr(stock.financials, "Total Revenue"),
            "earnings_cagr_3y": _cagr(stock.financials, "Net Income"),
            "sector": stock.info.get("sector"),
            "industry": stock.info.get("industry"),
            "long_business_summary": stock.info.get("longBusinessSummary"),
            "website": stock.info.get("website"),
            "full_time_employees": stock.info.get("fullTimeEmployees"),
            "country": stock.info.get("country"),
            "city": stock.info.get("city"),
        },
    }
    result["intelligence"] = _compute_intelligence(result, _screener_sr)
    result["delivery_signal"] = _compute_delivery_signal(stock.ticker)
    result["fd_benchmark"] = _compute_fd_benchmark(price, blended.base)
    result["forensic"] = _compute_forensic(stock)
    result["factor"] = _compute_factor(stock, is_financial_institution, _fx)

    # Record this score for forward-cohort tracking (idempotent per day, never raises).
    try:
        from app.intelligence.tracking import record_score_snapshot
        _sess = get_session()
        try:
            record_score_snapshot(_sess, result)
        finally:
            _sess.close()
    except Exception as _trk_err:
        logger.warning("Score snapshot recording failed for %s: %s", ticker, _trk_err)

    return result


def _compute_intelligence(analysis: dict, screener_result) -> dict:
    try:
        from app.intelligence.score import compute_orve_score
        return compute_orve_score(analysis, screener_result)
    except Exception as _e:
        logger.warning("Intelligence scoring failed: %s", _e)
        return {"orve_score": None, "verdict": None, "pillars": {}, "financial_health": {}, "red_flags": [], "green_flags": []}


def _compute_factor(stock, is_financial_institution: bool, fx: float) -> dict:
    """Piotroski F-Score + Magic Formula — a mechanical, rules-based lens
    alongside the discretionary DCF. Never raises — degrades to available=False."""
    try:
        from app.intelligence.factor_score import compute_factor_score
        return compute_factor_score(stock, is_financial=is_financial_institution, fx=fx)
    except Exception as _e:
        logger.warning("Factor scoring failed: %s", _e)
        return {
            "piotroski": {"available": False, "reason": "Computation error"},
            "magic_formula": {"available": False, "reason": "Computation error"},
        }


def _compute_forensic(stock) -> dict:
    """Altman Z''-Score + Beneish M-Score, computed from statements already
    fetched for this ticker. Never raises — degrades to available=False."""
    try:
        from app.intelligence.forensic_score import compute_forensic_score
        return compute_forensic_score(stock)
    except Exception as _e:
        logger.warning("Forensic scoring failed: %s", _e)
        return {
            "altman_z": {"available": False, "reason": "Computation error"},
            "beneish_m": {"available": False, "reason": "Computation error"},
        }


def _compute_delivery_signal(ticker: str) -> dict:
    """Delivery conviction read from our own NSE delivery data. Degrades to
    INSUFFICIENT (never raises) when the price DB isn't populated yet."""
    try:
        from app.data import store
        from app.intelligence.delivery import compute_delivery_signal, DeliverySignal
        conn = store.connect()
        try:
            isin = store.resolve_isin(ticker, conn)
            if not isin:
                return DeliverySignal("INSUFFICIENT", "neutral",
                                      "Delivery data unavailable",
                                      "No ISIN match for this ticker in the price DB.").to_dict()
            from app.intelligence.delivery import signal_for
            return signal_for(isin, conn).to_dict()
        finally:
            conn.close()
    except Exception as _e:
        logger.warning("Delivery signal failed for %s: %s", ticker, _e)
        from app.intelligence.delivery import DeliverySignal
        return DeliverySignal("INSUFFICIENT", "neutral", "Delivery data unavailable",
                              "Delivery % isn't available for this stock yet.").to_dict()


def _compute_fd_benchmark(current_price, fair_value) -> dict:
    """Frame the blend's fair value against a bank FD (SEBI-safe, conditional)."""
    try:
        from app.intelligence.fd_benchmark import fd_benchmark
        return fd_benchmark(current_price, fair_value).to_dict()
    except Exception as _e:
        logger.warning("FD benchmark failed: %s", _e)
        from app.intelligence.fd_benchmark import FDComparison
        return FDComparison(False, headline="FD comparison unavailable").to_dict()


@router.get("/analyze")
def analyze_get(ticker: str = "INFY.NS"):
    key = f"analyze:{ticker}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    result = _run_analysis(ticker, WeightsInput())
    cache.set(key, result, TTL_ANALYZE)
    return result


@router.get("/intelligence/track-record")
def intelligence_track_record():
    """Out-of-sample forward-return evidence for the ORVE Score. Groups realised
    returns by the verdict assigned at snapshot time. Cached briefly since it
    fetches live prices for matured cohorts."""
    key = "intel:track_record"
    cached = cache.get(key)
    if cached is not None:
        return cached
    from app.intelligence.tracking import compute_track_record
    session = get_session()
    try:
        result = compute_track_record(session)
    except Exception as exc:
        logger.warning("track record computation failed: %s", exc)
        result = {"total_snapshots": 0, "matured_measured": 0, "by_verdict": {}, "samples": [],
                  "error": "Track record temporarily unavailable"}
    finally:
        session.close()
    cache.set(key, result, 3600)  # 1h — forward returns move slowly
    return result


@router.post("/analyze")
def analyze_post(request: AnalyzeRequest):
    # Cache keyed by ticker only (default weights); custom weights bypass cache
    is_default = request.weights == WeightsInput()
    key = f"analyze:{request.ticker}"
    if is_default:
        cached = cache.get(key)
        if cached is not None:
            return cached
    result = _run_analysis(request.ticker, request.weights)
    if is_default:
        cache.set(key, result, TTL_ANALYZE)
    return result


@router.get("/settings/{ticker}")
def get_settings(ticker: str):
    session = get_session()
    try:
        row = session.get(ValuationSettings, ticker)
        if row is not None:
            return {
                "dcf_weight": row.dcf_weight,
                "multiples_weight": row.multiples_weight,
                "initial_growth_rate": row.initial_growth_rate,
                "terminal_growth_rate": row.terminal_growth_rate,
                "wacc": row.wacc,
                "projection_years": row.projection_years,
            }
        # No saved settings — return smart defaults based on sector/industry
        quote = get_quote(ticker)
        sector = quote.get("sector") if not quote.get("fetch_failed") else None
        industry = quote.get("industry") if not quote.get("fetch_failed") else None
        smart = get_smart_defaults(sector, industry)
        base = WeightsInput().model_dump()
        return {**base, **smart}
    finally:
        session.close()


@router.delete("/settings/{ticker}")
def reset_settings(ticker: str):
    """Delete saved settings so the ticker falls back to defaults."""
    session = get_session()
    try:
        row = session.get(ValuationSettings, ticker)
        if row is not None:
            session.delete(row)
            session.commit()
        return {"status": "reset"}
    finally:
        session.close()


@router.post("/settings/{ticker}")
def save_settings(ticker: str, weights: WeightsInput):
    session = get_session()
    try:
        row = session.get(ValuationSettings, ticker)
        if row is None:
            row = ValuationSettings(ticker=ticker, updated_at=datetime.now(timezone.utc))
            session.add(row)
        row.dcf_weight = weights.dcf_weight
        row.multiples_weight = weights.multiples_weight
        row.initial_growth_rate = weights.initial_growth_rate
        row.terminal_growth_rate = weights.terminal_growth_rate
        row.wacc = weights.wacc
        row.projection_years = weights.projection_years
        row.updated_at = datetime.now(timezone.utc)
        session.commit()
        return {"status": "saved"}
    finally:
        session.close()


@router.post("/snapshot")
def save_snapshot(request: AnalyzeRequest):
    result = _run_analysis(request.ticker, request.weights)
    session = get_session()
    try:
        snapshot = StockSnapshot(
            ticker=result["ticker"],
            fetched_at=datetime.now(timezone.utc),
            price=result["current_price"],
            financial_fields=result["fundamentals"],
            indicators={"signals": result["signals"]},
            valuation={"dcf": result["dcf"], "multiples": result["multiples"], "blended": result["blended"]},
        )
        session.add(snapshot)
        session.commit()
        return {"status": "saved", "snapshot_id": snapshot.id}
    finally:
        session.close()


def _ingest_ticker(ticker: str):
    """Fetch + ingest a ticker into a canonical CompanyDataset (live yfinance),
    then fill any missing fields from manually-entered data (Phase 3 §2.1),
    then attach best-effort screener.in shareholding/ROCE (§3). screener.in is
    best-effort by design: scrape_screener() never raises, so a screener
    outage or layout change degrades to "unavailable" and never breaks the
    valuation (§4.9)."""
    try:
        stock = fetch_stock_data(ticker)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    fx = fx_rate_to_price_currency(stock)
    ds = ingest_from_yfinance(stock, fx)
    manual = load_manual_data(ticker)
    if manual:
        ds = apply_manual_overrides(ds, manual)
    try:
        screener_result = scrape_screener(ticker)
        ds = merge_screener_data(ds, screener_result)
    except Exception:  # noqa: BLE001 — screener is best-effort; never let it break the core valuation
        pass
    return ds, manual


def _run_valuation(ticker: str, assumptions: dict) -> dict:
    ds, manual = _ingest_ticker(ticker)
    merged_assumptions = dict(assumptions)
    if manual:
        for method, overrides in valuation_overrides(manual).items():
            merged_assumptions[method] = {**overrides, **merged_assumptions.get(method, {})}
    workbench = build_workbench(ds, merged_assumptions)
    workbench["manual_entries"] = {field: d.to_dict() for field, d in manual.items()}
    return workbench


@router.get("/valuation/{ticker}")
def valuation_get(ticker: str):
    """Default workbench for a ticker, merging any saved assumption set."""
    session = get_session()
    try:
        saved = session.get(ValuationAssumptionSet, ticker)
        assumptions = saved.assumptions if saved else {}
    finally:
        session.close()
    return _run_valuation(ticker, assumptions)


@router.post("/valuation")
def valuation_post(request: ValuationRequest):
    """Live recompute with the user's current assumption set (sliders/segments)."""
    return _run_valuation(request.ticker, request.assumptions)


@router.get("/manual-entry/{ticker}")
def list_manual_entries(ticker: str):
    """All manually-entered figures for a ticker, with provenance."""
    return {field: d.to_dict() for field, d in load_manual_data(ticker).items()}


@router.post("/manual-entry/{ticker}")
def save_manual_entry(ticker: str, request: ManualEntryRequest):
    """Save one user-entered figure (§2.1). Rejects unknown fields outright —
    manual entry only fills fields the engine actually understands."""
    if not known_field(request.field):
        raise HTTPException(status_code=400, detail=f"unknown manual-entry field: {request.field!r}")
    try:
        as_of = date.fromisoformat(request.as_of)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="as_of must be an ISO date (YYYY-MM-DD)") from exc
    entry = ManualEntryInput(request.field, request.value, as_of, request.estimate, request.rationale)
    datum = build_manual_datum(entry)  # validates unit/field before writing
    save_manual_datum(ticker, request.field, request.value, request.as_of, datum.provenance.source.value, request.rationale)
    return {"status": "saved", "field": request.field}


@router.delete("/manual-entry/{ticker}/{field}")
def delete_manual_entry(ticker: str, field: str):
    delete_manual_datum(ticker, field)
    return {"status": "deleted", "field": field}


@router.get("/valuation/{ticker}/assumptions")
def get_assumptions(ticker: str):
    session = get_session()
    try:
        row = session.get(ValuationAssumptionSet, ticker)
        if row is None:
            return {"ticker": ticker, "archetype": None, "assumptions": {}}
        return {"ticker": ticker, "archetype": row.archetype, "assumptions": row.assumptions}
    finally:
        session.close()


@router.post("/valuation/{ticker}/assumptions")
def save_assumptions(ticker: str, request: ValuationRequest):
    session = get_session()
    try:
        row = session.get(ValuationAssumptionSet, ticker)
        if row is None:
            row = ValuationAssumptionSet(ticker=ticker, updated_at=datetime.now(timezone.utc))
            session.add(row)
        row.archetype = request.assumptions.get("archetype")
        row.assumptions = request.assumptions
        row.updated_at = datetime.now(timezone.utc)
        session.commit()
        return {"status": "saved"}
    finally:
        session.close()


@router.delete("/valuation/{ticker}/assumptions")
def reset_assumptions(ticker: str):
    """Reset to defaults by deleting the saved assumption set (§3.4)."""
    session = get_session()
    try:
        row = session.get(ValuationAssumptionSet, ticker)
        if row is not None:
            session.delete(row)
            session.commit()
        return {"status": "reset"}
    finally:
        session.close()


@router.post("/valuation/{ticker}/snapshot")
def save_dossier(ticker: str, request: ValuationRequest):
    """Save a reproducible dossier: data + as_of + assumptions + code version."""
    ds, _manual = _ingest_ticker(ticker)
    workbench = build_workbench(ds, request.assumptions)
    created_at = datetime.now(timezone.utc)
    payload = reproducibility_snapshot(
        ticker, ds.to_dict(), workbench["router"], request.assumptions, created_at.isoformat()
    )
    session = get_session()
    try:
        snap = DossierSnapshot(ticker=ticker, created_at=created_at, code_version=CODE_VERSION, payload=payload)
        session.add(snap)
        session.commit()
        return {"status": "saved", "snapshot_id": snap.id, "code_version": CODE_VERSION}
    finally:
        session.close()


@router.post("/valuation-narrative")
def valuation_narrative(request: NarrativeRequest):
    try:
        text = generate_valuation_narrative(request.ticker, request.ticker, request.computed_numbers)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    guard = verify_narrative_numbers(text, request.computed_numbers)
    return {"narrative": text, "model": _LLM_MODEL, "guard": {"ok": guard.ok, "unverified": guard.unverified}}


@router.post("/narrative")
def narrative(request: NarrativeRequest):
    try:
        stock = fetch_stock_data(request.ticker)
        company_name = stock.info.get("longName", request.ticker)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        _raise_for_yf(exc)
    try:
        text = generate_narrative(request.ticker, company_name, request.computed_numbers)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    guard = verify_narrative_numbers(text, request.computed_numbers)
    return {"narrative": text, "model": _LLM_MODEL, "guard": {"ok": guard.ok, "unverified": guard.unverified}}


@router.get("/corporate-actions/{ticker}")
def corporate_actions(ticker: str):
    """Return dividend history, bonus shares, and stock splits for a ticker."""
    from app.data import store
    try:
        actions, info = store.actions_with_info(ticker, use_session=True)
        currency = info.get("currency", "INR")

        dividends = []
        splits = []

        for dt, row in actions.iterrows():
            date_str = dt.strftime("%Y-%m-%d")
            if row.get("Dividends", 0) > 0:
                dividends.append({"date": date_str, "amount": round(float(row["Dividends"]), 4), "currency": currency})
            if row.get("Stock Splits", 0) > 0:
                ratio = float(row["Stock Splits"])
                if ratio == 2.0:
                    label = "Bonus 1:1 — 1 free share per 1 held"
                elif ratio == 1.5:
                    label = "Bonus 1:2 — 1 free share per 2 held"
                elif ratio == 1.25:
                    label = "Bonus 1:4 — 1 free share per 4 held"
                elif ratio > 1.0:
                    label = f"Stock Split / Bonus ({ratio}x)"
                else:
                    label = f"Reverse Split ({ratio}x)"
                splits.append({"date": date_str, "ratio": ratio, "label": label})

        result = {
            "ticker": ticker,
            "currency": currency,
            "dividends": list(reversed(dividends[-20:])),
            "splits": list(reversed(splits)),
        }
        # yfinance returned an empty action set (rate-limited) — fall back to NSE
        if not result["dividends"] and not result["splits"] and ticker.upper().endswith((".NS", ".BO")):
            from app.data.corporate_actions import get_nse_corporate_actions
            nse = get_nse_corporate_actions(ticker)
            if not nse.get("fetch_failed") and (nse["dividends"] or nse["splits"]):
                return nse
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("corporate_actions (yfinance) failed for %s: %s — trying NSE", ticker, exc)
        if ticker.upper().endswith((".NS", ".BO")):
            try:
                from app.data.corporate_actions import get_nse_corporate_actions
                nse = get_nse_corporate_actions(ticker)
                if not nse.get("fetch_failed"):
                    return nse
            except Exception:
                pass
        return {"ticker": ticker, "currency": "INR", "dividends": [], "splits": [], "fetch_failed": True}


@router.get("/macro-context/{ticker}")
def macro_context(ticker: str):
    """Return sector-specific macro indicators, sector index pulse, and scenario narratives."""
    key = f"macro:{ticker}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        stock = fetch_stock_data(ticker)
        sector = stock.info.get("sector")
        industry = stock.info.get("industry")
        # yfinance sector is empty when rate-limited — fall back to screener's
        # classification breadcrumb so macro stays sector-specific, not generic.
        if (not sector) and ticker.upper().endswith((".NS", ".BO")):
            try:
                from app.data.screener import scrape_screener
                _sr = scrape_screener(ticker)
                if not _sr.fetch_failed and _sr.fundamentals_raw:
                    sector = sector or _sr.fundamentals_raw.get("sector")
                    industry = industry or _sr.fundamentals_raw.get("industry")
            except Exception:
                pass
        result = build_macro_context(ticker, sector, industry)
        cache.set(key, result, TTL_MACRO)
        return result
    except Exception as exc:
        _raise_for_yf(exc)


@router.get("/peers/universe/status")
def universe_status():
    """Return peer universe cache stats — useful to monitor background build."""
    from app.peers.universe import get_universe_status
    return get_universe_status()


@router.get("/peers/{ticker}")
def peer_comparison(ticker: str):
    """Return a full peer comparison for the given ticker."""
    key = f"peers:{ticker}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        stock = fetch_stock_data(ticker)
        info = stock.info or {}
        # yfinance sector/industry is empty when rate-limited — patch from
        # screener so the peer group can be matched at all.
        from app.data.screener import patch_info_from_screener
        info = patch_info_from_screener(ticker, info)
        if not info.get("sector"):
            raise HTTPException(status_code=404, detail=f"No sector data for {ticker}")
        result = build_peer_comparison(ticker, info)
        cache.set(key, result, TTL_PEERS)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        _raise_for_yf(exc)


@router.get("/peers/{ticker}/similar")
def similar_businesses(ticker: str, top_n: int = 5, cross_sector_only: bool = False):
    """Fundamentals-similarity search — businesses with a close pillar-score
    fingerprint (value/quality/moat/safety/growth), not just a shared sector
    tag. Complements /peers/{ticker} rather than replacing it."""
    from app.peers.similarity import find_similar_businesses
    try:
        return find_similar_businesses(ticker, top_n=top_n, cross_sector_only=cross_sector_only)
    except Exception as exc:
        logger.warning("Similarity search failed for %s: %s", ticker, exc)
        return {"available": False, "reason": "Computation error"}


@router.get("/earnings/{ticker}")
def earnings_tracker(ticker: str):
    """Return earnings calendar + historical surprise tracker for the given ticker."""
    key = f"earnings:{ticker}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        result = build_earnings_tracker(ticker)
        cache.set(key, result, TTL_EARNINGS)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        _raise_for_yf(exc)


@router.get("/quote/{ticker}")
def quote(ticker: str):
    """Lightweight quote — price, day change, P/E, 52w range. Used by Watchlist/Portfolio."""
    key = f"quote:{ticker}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    result = get_quote(ticker)
    if not result.get("fetch_failed"):
        cache.set(key, result, TTL_QUOTE)
    return result


@router.post("/quotes")
def quotes_batch(body: dict):
    """Batch quote fetch for multiple tickers. Body: {"tickers": ["INFY.NS", ...]}"""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    tickers = body.get("tickers", [])[:20]  # cap at 20 to prevent abuse

    def _fetch(t):
        key = f"quote:{t}"
        cached = cache.get(key)
        if cached is not None:
            return cached
        result = get_quote(t)
        if not result.get("fetch_failed"):
            cache.set(key, result, TTL_QUOTE)
        return result

    results = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(_fetch, t): t for t in tickers}
        for future in as_completed(futures):
            t = futures[future]
            results[t] = future.result()
    return results


@router.get("/shareholding/{ticker}")
def shareholding(ticker: str):
    """Return shareholding pattern + 12-quarter history from Screener.in."""
    key = f"holding:{ticker}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    result = get_shareholding_pattern(ticker)
    if not result.get("fetch_failed"):
        cache.set(key, result, TTL_HOLDING)
    return result


@router.get("/business-summary/{ticker}")
def business_summary(ticker: str):
    """Return LLM-extracted structured business summary: tagline + revenue drivers + customer segments."""
    key = f"biz:{ticker}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        stock = fetch_stock_data(ticker)
        description = stock.info.get("longBusinessSummary", "")
        if not description:
            raise HTTPException(status_code=404, detail="No business description available for this ticker.")
        sector = stock.info.get("sector", "")
        industry = stock.info.get("industry", "")
        result = generate_business_summary(description, sector, industry)
        cache.set(key, result, TTL_BIZ)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        _raise_for_yf(exc)


@router.get("/bulk-deals/{ticker}")
def bulk_deals_for_ticker(ticker: str):
    """Return today's NSE bulk deals for a specific stock.

    Uses nsearchives.nseindia.com (static CDN) — no Akamai session needed.
    Cached for 30 min since the file only updates after market close.
    """
    key = f"bulk:{ticker}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    result = get_bulk_deals(ticker)
    cache.set(key, result, TTL_BULK)
    return result


@router.get("/bulk-deals")
def bulk_deals_all():
    """Return all of today's NSE bulk deals (market-wide)."""
    key = "bulk:all"
    cached = cache.get(key)
    if cached is not None:
        return cached
    result = get_bulk_deals(symbol=None)
    cache.set(key, result, TTL_BULK)
    return result


@router.get("/options/{ticker}")
def options_chain(ticker: str, expiry: str | None = None):
    """Return live NSE options chain for an F&O eligible stock.

    ticker: e.g. INFY.NS or INFY
    expiry: optional "DD-Mon-YYYY" string; defaults to nearest expiry
    Cached for 3 min — options data is live and changes frequently.
    """
    key = f"options:{ticker}:{expiry or 'nearest'}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    result = get_options_chain(ticker, expiry=expiry)
    cache.set(key, result, TTL_OPTIONS)
    return result


@router.post("/alerts")
def create_alert(body: dict, user_id: str = Depends(require_user)):
    """Create a price alert for the authenticated user.

    body: { ticker, target_price, direction ("above"|"below"), note? }
    """
    ticker = (body.get("ticker") or "").strip().upper()
    target = body.get("target_price")
    direction = (body.get("direction") or "").lower()
    note = (body.get("note") or "").strip() or None

    if not ticker:
        raise HTTPException(status_code=422, detail="ticker is required")
    if target is None or not isinstance(target, (int, float)):
        raise HTTPException(status_code=422, detail="target_price must be a number")
    if direction not in ("above", "below"):
        raise HTTPException(status_code=422, detail="direction must be 'above' or 'below'")

    session = get_session()
    try:
        alert = PriceAlert(user_id=user_id, ticker=ticker, target_price=float(target), direction=direction, note=note)
        session.add(alert)
        session.commit()
        session.refresh(alert)
        return _alert_to_dict(alert)
    finally:
        session.close()


@router.get("/alerts")
def list_alerts(user_id: str = Depends(require_user)):
    """Return this user's alerts (triggered and pending), newest first."""
    session = get_session()
    try:
        alerts = (session.query(PriceAlert)
                  .filter_by(user_id=user_id)
                  .order_by(PriceAlert.created_at.desc()).all())
        return [_alert_to_dict(a) for a in alerts]
    finally:
        session.close()


@router.delete("/alerts/{alert_id}")
def delete_alert(alert_id: int, user_id: str = Depends(require_user)):
    """Delete one of this user's alerts by ID."""
    session = get_session()
    try:
        alert = session.get(PriceAlert, alert_id)
        if not alert or alert.user_id != user_id:
            raise HTTPException(status_code=404, detail="Alert not found")
        session.delete(alert)
        session.commit()
        return {"deleted": alert_id}
    finally:
        session.close()


@router.post("/alerts/{alert_id}/seen")
def mark_alert_seen(alert_id: int, user_id: str = Depends(require_user)):
    """Mark one of this user's triggered alerts as seen."""
    session = get_session()
    try:
        alert = session.get(PriceAlert, alert_id)
        if not alert or alert.user_id != user_id:
            raise HTTPException(status_code=404, detail="Alert not found")
        alert.seen = True
        session.commit()
        return {"ok": True}
    finally:
        session.close()


def _alert_to_dict(a: PriceAlert) -> dict:
    return {
        "id": a.id,
        "user_id": a.user_id,
        "ticker": a.ticker,
        "target_price": a.target_price,
        "direction": a.direction,
        "note": a.note,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "triggered_at": a.triggered_at.isoformat() if a.triggered_at else None,
        "triggered_price": a.triggered_price,
        "seen": a.seen,
    }


@router.post("/macro-narrative")
def macro_narrative(request: dict):
    """Generate an LLM macro synthesis for a stock given pre-fetched macro context."""
    ticker = request.get("ticker", "")
    macro_data = request.get("macro_data", {})
    try:
        stock = fetch_stock_data(ticker)
        company_name = stock.info.get("longName", ticker)
        text = generate_macro_narrative(ticker, company_name, macro_data)
        return {"narrative": text}
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        _raise_for_yf(exc)


# ─── ORVE Score Change Alerts ────────────────────────────────────────────


def _parse_alert_detail(detail: str | None) -> dict | None:
    """Parse alert detail — new alerts store JSON; old ones store plain text."""
    if not detail:
        return None
    try:
        import json as _json
        parsed = _json.loads(detail)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return {"summary": detail}


@router.get("/intelligence/alerts")
def list_intelligence_alerts():
    session = get_session()
    try:
        alerts = (
            session.query(OrveScoreAlert)
            .order_by(OrveScoreAlert.created_at.desc())
            .limit(50)
            .all()
        )
        return {
            "alerts": [
                {
                    "id": a.id,
                    "ticker": a.ticker,
                    "company_name": a.company_name,
                    "kind": a.kind,
                    "old_score": a.old_score,
                    "new_score": a.new_score,
                    "old_verdict": a.old_verdict,
                    "new_verdict": a.new_verdict,
                    "detail": a.detail,
                    "archaeology": _parse_alert_detail(a.detail),
                    "created_at": a.created_at.isoformat(),
                    "seen": a.seen,
                }
                for a in alerts
            ]
        }
    finally:
        session.close()


@router.post("/intelligence/alerts/{alert_id}/seen")
def mark_intelligence_alert_seen(alert_id: int):
    session = get_session()
    try:
        a = session.get(OrveScoreAlert, alert_id)
        if a:
            a.seen = True
            session.commit()
        return {"status": "ok"}
    finally:
        session.close()


@router.delete("/intelligence/alerts/{alert_id}")
def delete_intelligence_alert(alert_id: int):
    session = get_session()
    try:
        a = session.get(OrveScoreAlert, alert_id)
        if a:
            session.delete(a)
            session.commit()
        return {"status": "deleted"}
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Decision Journal
# ---------------------------------------------------------------------------

class DecisionLogCreate(BaseModel):
    user_id: str = DEFAULT_USER_ID
    ticker: str
    company_name: str | None = None
    action: str  # BUY | SELL | WATCH
    price_at_decision: float | None = None
    quantity: float | None = None
    orve_score: float | None = None
    verdict: str | None = None
    fair_value: float | None = None
    margin_of_safety_pct: float | None = None
    drivers: list[str] | None = None
    triggers: list[str] | None = None
    pillars: dict | None = None
    notes: str | None = None


@router.get("/journal")
def list_journal(user_id: str = Depends(require_user)):
    """Return this user's decision log entries, newest first, with current return."""
    from app.db.models import DecisionLog, OrveScoreSnapshot
    session = get_session()
    try:
        rows = (session.query(DecisionLog)
                .filter_by(user_id=user_id)
                .order_by(DecisionLog.created_at.desc()).all())

        # Fetch most-recent snapshot price per ticker (cheap — no live fetch)
        tickers = list({r.ticker for r in rows})
        price_map = {}
        for t in tickers:
            snap = (session.query(OrveScoreSnapshot)
                    .filter_by(ticker=t)
                    .order_by(OrveScoreSnapshot.snapshot_date.desc())
                    .first())
            if snap and snap.price_at_snapshot:
                price_map[t] = snap.price_at_snapshot

        def _return_pct(r):
            cur = price_map.get(r.ticker)
            if cur and r.price_at_decision and r.price_at_decision > 0:
                return round((cur - r.price_at_decision) / r.price_at_decision * 100, 1)
            return None

        def _age_days(dt):
            # SQLite drops tzinfo on read, so a stored aware datetime comes back
            # naive — coerce to UTC before subtracting to avoid a TypeError.
            if not dt:
                return None
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return (datetime.now(timezone.utc) - dt).days

        return {"decisions": [
            {
                "id": r.id,
                "ticker": r.ticker,
                "company_name": r.company_name,
                "action": r.action,
                "price_at_decision": r.price_at_decision,
                "quantity": r.quantity,
                "orve_score": r.orve_score,
                "verdict": r.verdict,
                "fair_value": r.fair_value,
                "margin_of_safety_pct": r.margin_of_safety_pct,
                "drivers": r.drivers,
                "triggers": r.triggers,
                "pillars": r.pillars,
                "notes": r.notes,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
                "age_days": _age_days(r.created_at),
                "current_return_pct": _return_pct(r),
                "current_price": price_map.get(r.ticker),
                "sell_review_needed": (
                    r.action == "BUY"
                    and (_return_pct(r) or 0) >= 30
                ),
            }
            for r in rows
        ]}
    finally:
        session.close()


@router.get("/morning-brief")
def morning_brief(user_id: str = Depends(require_user), max_items: int = Query(5, ge=1, le=10)):
    """What changed overnight in this user's tracked stocks."""
    from app.intelligence.morning_brief import brief_for
    try:
        return brief_for(user_id, max_items=max_items).to_dict()
    except Exception as _e:
        logger.warning("Morning brief failed: %s", _e)
        from app.intelligence.morning_brief import MorningBrief
        return MorningBrief(headline="Nothing to report yet").to_dict()


@router.get("/journal/scorecard")
def journal_scorecard(user_id: str = Depends(require_user)):
    """You-vs-the-model: grade this user's overrides of the model in hindsight."""
    from app.db.models import DecisionLog, OrveScoreSnapshot
    from app.intelligence.scorecard import compute_scorecard
    session = get_session()
    try:
        rows = session.query(DecisionLog).filter_by(user_id=user_id).all()
        decisions = [{
            "ticker": r.ticker, "company_name": r.company_name, "action": r.action,
            "verdict": r.verdict, "price_at_decision": r.price_at_decision, "quantity": r.quantity,
        } for r in rows]

        price_map: dict = {}
        for t in {r.ticker for r in rows}:
            snap = (session.query(OrveScoreSnapshot)
                    .filter_by(ticker=t)
                    .order_by(OrveScoreSnapshot.snapshot_date.desc()).first())
            if snap and snap.price_at_snapshot:
                price_map[t] = snap.price_at_snapshot

        return compute_scorecard(decisions, price_map).to_dict()
    finally:
        session.close()


@router.post("/journal")
def create_journal_entry(body: DecisionLogCreate, user_id: str = Depends(require_user)):
    """Log a new investment decision."""
    from app.db.models import DecisionLog
    session = get_session()
    try:
        entry = DecisionLog(
            user_id=user_id,
            ticker=body.ticker.upper(),
            company_name=body.company_name,
            action=body.action.upper(),
            price_at_decision=body.price_at_decision,
            quantity=body.quantity,
            orve_score=body.orve_score,
            verdict=body.verdict,
            fair_value=body.fair_value,
            margin_of_safety_pct=body.margin_of_safety_pct,
            drivers=body.drivers,
            triggers=body.triggers,
            pillars=body.pillars,
            notes=body.notes,
        )
        session.add(entry)
        session.commit()
        session.refresh(entry)
        return {"id": entry.id, "status": "created"}
    finally:
        session.close()


@router.delete("/journal/{entry_id}")
def delete_journal_entry(entry_id: int, user_id: str = Depends(require_user)):
    from app.db.models import DecisionLog
    session = get_session()
    try:
        e = session.get(DecisionLog, entry_id)
        if e and e.user_id == user_id:
            session.delete(e)
            session.commit()
        return {"status": "deleted"}
    finally:
        session.close()


@router.post("/journal/{entry_id}/review")
def mark_journal_reviewed(entry_id: int, user_id: str = Depends(require_user)):
    from app.db.models import DecisionLog
    session = get_session()
    try:
        e = session.get(DecisionLog, entry_id)
        if e and e.user_id == user_id:
            e.reviewed_at = datetime.now(timezone.utc)
            session.commit()
        return {"status": "ok"}
    finally:
        session.close()


@router.get("/journal/{entry_id}/compare")
def compare_journal_entry(entry_id: int, user_id: str = Depends(require_user)):
    """On the day you logged this decision, what was the best-scoring
    alternative in the same sector, and how did it actually do? See
    app/intelligence/comparative_journal.py for the honest scoping note —
    this only works for decisions that fall within the nightly scoring
    batch's coverage window, and degrades clearly (not silently) otherwise."""
    from app.intelligence.comparative_journal import compare_decision_to_best_alternative
    from dataclasses import asdict
    try:
        result = compare_decision_to_best_alternative(entry_id, user_id)
        return asdict(result)
    except Exception as exc:
        logger.warning("compare_journal_entry failed for %s: %s", entry_id, exc)
        return {"available": False, "reason": "Computation error"}


# ---------------------------------------------------------------------------
# Position Sizing
# ---------------------------------------------------------------------------

class PositionSizingRequest(BaseModel):
    ticker: str
    orve_score: float
    margin_of_safety_pct: float  # can be negative
    portfolio_value: float       # user's total portfolio in same currency
    sector_concentration_pct: float = 0.0  # current % of portfolio in this sector


@router.post("/position-sizing")
def compute_position_sizing(body: PositionSizingRequest):
    """Kelly-lite position size: how much to allocate given score, MoS, and portfolio context."""
    conviction = max(0.0, min(body.orve_score / 100, 1.0))
    edge = max(0.0, body.margin_of_safety_pct / 100)  # only positive MoS counts

    # Raw: conviction × edge × 2 (full Kelly at score=100, MoS=50% → 100%)
    raw_pct = conviction * edge * 2.0

    # Sector cap: never push sector above 30%
    sector_room = max(0.0, 0.30 - body.sector_concentration_pct / 100)

    # Single-stock cap: never more than 10% in one name
    single_cap = 0.10

    suggested_pct = min(raw_pct, sector_room, single_cap)
    suggested_amount = suggested_pct * body.portfolio_value

    # Build reasoning
    constraints = []
    if raw_pct > single_cap:
        constraints.append(f"capped at 10% single-stock limit (raw score implied {raw_pct*100:.0f}%)")
    if raw_pct > sector_room and sector_room < single_cap:
        constraints.append(f"sector already at {body.sector_concentration_pct:.0f}% — room for {sector_room*100:.0f}% more before hitting 30% cap")
    if edge <= 0:
        constraints.append("margin of safety is negative — price above fair value; sizing set to 0")
        suggested_pct = 0.0
        suggested_amount = 0.0

    if suggested_pct == 0.0:
        label = "Do not add — no margin of safety or insufficient conviction"
    elif suggested_pct < 0.03:
        label = "Starter position only — low conviction or thin margin of safety"
    elif suggested_pct < 0.06:
        label = "Moderate position — reasonable risk/reward"
    else:
        label = "Full position — high conviction with meaningful margin of safety"

    return {
        "suggested_pct": round(suggested_pct * 100, 1),
        "suggested_amount": round(suggested_amount, 0),
        "label": label,
        "constraints": constraints,
        "inputs": {
            "conviction_score": round(conviction * 100, 0),
            "edge_mos_pct": round(edge * 100, 1),
            "raw_uncapped_pct": round(raw_pct * 100, 1),
            "sector_room_pct": round(sector_room * 100, 1),
        },
    }


# ---------------------------------------------------------------------------
# Anti-Portfolio
# ---------------------------------------------------------------------------

@router.get("/anti-portfolio")
def anti_portfolio(user_id: str = Depends(require_user)):
    """Stocks you analysed but never logged a decision for — tracked anyway.
    Shows what you passed on and what it returned since you first looked."""
    from app.db.models import DecisionLog, OrveScoreSnapshot
    session = get_session()
    try:
        # Tickers that have a decision log entry for this user
        logged = {r.ticker for r in
                  session.query(DecisionLog.ticker).filter_by(user_id=user_id).distinct()}

        # All analysed tickers with at least one snapshot
        all_snaps = session.query(OrveScoreSnapshot).all()

        # Group by ticker, keeping first snapshot (when you first looked)
        first_snap: dict = {}
        latest_snap: dict = {}
        for s in all_snaps:
            if s.ticker not in first_snap or s.snapshot_date < first_snap[s.ticker].snapshot_date:
                first_snap[s.ticker] = s
            if s.ticker not in latest_snap or s.snapshot_date > latest_snap[s.ticker].snapshot_date:
                latest_snap[s.ticker] = s

        results = []
        for ticker, snap in first_snap.items():
            if ticker in logged:
                continue  # skip: user acted on this one
            if not snap.price_at_snapshot or snap.price_at_snapshot <= 0:
                continue
            latest = latest_snap.get(ticker)
            cur_price = latest.price_at_snapshot if latest else None
            ret = (
                round((cur_price - snap.price_at_snapshot) / snap.price_at_snapshot * 100, 1)
                if cur_price and cur_price > 0 else None
            )
            results.append({
                "ticker": ticker,
                "company_name": snap.company_name,
                "first_looked": snap.snapshot_date,
                "verdict_then": snap.verdict,
                "score_then": snap.orve_score,
                "price_then": round(snap.price_at_snapshot, 2),
                "price_now": round(cur_price, 2) if cur_price else None,
                "return_pct": ret,
                "days_ago": (date.today() - datetime.fromisoformat(snap.snapshot_date).date()).days
                    if snap.snapshot_date else None,
            })

        results.sort(key=lambda x: x.get("return_pct") or 0, reverse=True)
        return {"stocks": results, "total": len(results)}
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Market Regime
# ---------------------------------------------------------------------------

@router.get("/macro/regime")
def macro_regime():
    """Current Nifty 50 PE vs 5-year historical percentile."""
    from app.data.market_regime import get_market_regime
    try:
        return get_market_regime()
    except Exception as e:
        logger.warning("macro_regime error: %s", e)
        return {"current_pe": None, "percentile_5yr": None, "label": "unavailable", "error": str(e)}


# ---------------------------------------------------------------------------
# Assumption Honesty
# ---------------------------------------------------------------------------

@router.get("/journal/assumption-outcomes")
def assumption_outcomes():
    """Compare saved Workbench assumptions vs what actually happened for each ticker."""
    from app.db.models import AssumptionOutcome, ValuationSettings
    session = get_session()
    try:
        rows = session.query(AssumptionOutcome).order_by(AssumptionOutcome.measured_at.desc()).all()

        # Group by ticker
        by_ticker: dict = {}
        for r in rows:
            if r.ticker not in by_ticker:
                by_ticker[r.ticker] = {"ticker": r.ticker, "company_name": r.company_name, "outcomes": []}
            by_ticker[r.ticker]["outcomes"].append({
                "key": r.assumption_key,
                "assumed": r.assumed_value,
                "actual": r.actual_value,
                "error": r.error,
                "measured_at": r.measured_at.isoformat() if r.measured_at else None,
            })

        # Aggregate bias
        all_errors = [r.error for r in rows if r.error is not None and r.assumption_key in ("ebitda_growth", "initial_growth_rate")]
        avg_bias = round(sum(all_errors) / len(all_errors), 2) if all_errors else None

        return {
            "by_ticker": list(by_ticker.values()),
            "aggregate": {
                "n_observations": len(all_errors),
                "avg_growth_error": avg_bias,
                "bias_label": (
                    f"You overestimate growth by avg {abs(avg_bias):.1f}%" if avg_bias and avg_bias < 0
                    else f"You underestimate growth by avg {avg_bias:.1f}%" if avg_bias and avg_bias > 0
                    else None
                ),
            },
        }
    finally:
        session.close()


@router.post("/journal/measure-assumptions")
def measure_assumptions():
    """Scheduler-triggered: compare saved assumptions vs latest actuals for mature tickers.
    'Mature' means assumption was saved >= 365 days ago and we now have a newer financial snapshot."""
    from app.db.models import AssumptionOutcome, ValuationSettings, OrveScoreSnapshot
    from app.data.dataset import ingest_from_yfinance
    session = get_session()
    created = 0
    try:
        settings = session.query(ValuationSettings).all()
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None)
        for s in settings:
            if not s.overrides:
                continue
            # Only evaluate if saved > 365 days ago
            age_days = (cutoff - s.updated_at).days if s.updated_at else 0
            if age_days < 365:
                continue

            # Check if already measured recently (within 90 days)
            existing = (
                session.query(AssumptionOutcome)
                .filter_by(ticker=s.ticker)
                .order_by(AssumptionOutcome.measured_at.desc())
                .first()
            )
            if existing and existing.measured_at:
                days_since = (cutoff - existing.measured_at.replace(tzinfo=None)).days
                if days_since < 90:
                    continue

            try:
                data = ingest_from_yfinance(s.ticker)
                if not data:
                    continue
                fund = data.get("fundamentals") or {}
                overrides = s.overrides or {}

                # Compare EBITDA growth assumption vs actual
                assumed_growth = overrides.get("initial_growth_rate") or overrides.get("ebitda_growth")
                actual_growth = fund.get("ebitda_growth_3yr") or fund.get("revenue_growth_3yr")
                if assumed_growth is not None and actual_growth is not None:
                    session.add(AssumptionOutcome(
                        ticker=s.ticker,
                        company_name=data.get("company_name"),
                        assumption_key="initial_growth_rate",
                        assumed_value=round(float(assumed_growth), 4),
                        actual_value=round(float(actual_growth), 4),
                        error=round(float(actual_growth) - float(assumed_growth), 4),
                        saved_at=s.updated_at,
                        measured_at=datetime.now(timezone.utc).replace(tzinfo=None),
                    ))
                    created += 1

                # Compare WACC assumption vs actual WACC from fundamentals
                assumed_wacc = overrides.get("wacc") or overrides.get("discount_rate")
                actual_wacc = fund.get("wacc")
                if assumed_wacc is not None and actual_wacc is not None:
                    session.add(AssumptionOutcome(
                        ticker=s.ticker,
                        company_name=data.get("company_name"),
                        assumption_key="wacc",
                        assumed_value=round(float(assumed_wacc), 4),
                        actual_value=round(float(actual_wacc), 4),
                        error=round(float(actual_wacc) - float(assumed_wacc), 4),
                        saved_at=s.updated_at,
                        measured_at=datetime.now(timezone.utc).replace(tzinfo=None),
                    ))
                    created += 1

            except Exception as e:
                logger.warning("measure_assumptions ticker=%s: %s", s.ticker, e)

        if created:
            session.commit()
        return {"measured": created}
    finally:
        session.close()


# ---------------------------------------------------------------------------
# NSE Earnings Calendar
# ---------------------------------------------------------------------------

@router.get("/macro/earnings-calendar")
def earnings_calendar():
    """NSE earnings events for the next 30 days for tracked tickers."""
    from app.data.nse_events import get_earnings_calendar
    try:
        return get_earnings_calendar()
    except Exception as e:
        logger.warning("earnings_calendar error: %s", e)
        return {"events": [], "error": str(e)}


# ---------------------------------------------------------------------------
# Promoter / Insider Transactions
# ---------------------------------------------------------------------------

@router.get("/insider/{ticker}")
def insider_transactions(ticker: str):
    """Recent promoter / bulk-deal transactions for a ticker."""
    from app.data.bulk_deals import get_bulk_deals
    try:
        return get_bulk_deals(ticker)
    except Exception as e:
        logger.warning("insider_transactions ticker=%s error: %s", ticker, e)
        return {"deals": [], "error": str(e)}


# ---------------------------------------------------------------------------
# Concall Transcript Digestion
# ---------------------------------------------------------------------------

@router.get("/concall/{ticker}")
def get_concall_summaries(ticker: str):
    """Return stored concall summaries for a ticker, newest first."""
    from app.db.models import ConcallSummary
    session = get_session()
    try:
        # Purge stale entries that still point to old broken BSE AttachLive URLs
        session.query(ConcallSummary).filter(
            ConcallSummary.ticker == ticker,
            ConcallSummary.pdf_url.like("%bseindia.com/xml-data%"),
        ).delete(synchronize_session=False)
        session.commit()

        rows = (
            session.query(ConcallSummary)
            .filter_by(ticker=ticker)
            .order_by(ConcallSummary.doc_date.desc())
            .limit(6)
            .all()
        )
        return {
            "ticker": ticker,
            "summaries": [
                {
                    "id": r.id,
                    "quarter": r.quarter,
                    "date": r.doc_date,
                    "doc_date": r.doc_date,
                    "subject": r.doc_subject,
                    "doc_subject": r.doc_subject,
                    "pdf_url": r.pdf_url,
                    "summary": r.summary_json,
                    "fetched_at": r.fetched_at.isoformat() if r.fetched_at else None,
                }
                for r in rows
            ],
        }
    finally:
        session.close()


@router.post("/concall/{ticker}/refresh")
def refresh_concall(ticker: str):
    """Fetch latest concall docs from NSE, summarise, and store. Slow — up to 30s."""
    session = get_session()
    try:
        from app.intelligence.concall import fetch_and_store_concall
        # Get company name from latest snapshot
        from app.db.models import OrveScoreSnapshot
        snap = (
            session.query(OrveScoreSnapshot)
            .filter_by(ticker=ticker)
            .order_by(OrveScoreSnapshot.snapshot_date.desc())
            .first()
        )
        company_name = snap.company_name if snap else ticker
        # Clear stale cached entries so URL fixes take effect on refresh
        from app.db.models import ConcallSummary
        session.query(ConcallSummary).filter_by(ticker=ticker).delete()
        session.commit()
        stored, fetch_status = fetch_and_store_concall(ticker, company_name, session)
        return {
            "ticker": ticker,
            "summaries_stored": len(stored),
            "summaries": stored,
            "fetch_status": fetch_status,
        }
    except Exception as e:
        logger.warning("concall refresh failed for %s: %s", ticker, e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Weight Backtesting
# ---------------------------------------------------------------------------

@router.get("/backtest/weights")
def weight_backtest():
    """Optimise ORVE pillar weights from realised forward returns. Returns 'insufficient_data' until 20 mature cohorts."""
    session = get_session()
    try:
        from app.intelligence.weight_backtest import run_weight_backtest
        return run_weight_backtest(session)
    except Exception as e:
        logger.warning("weight_backtest error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()
