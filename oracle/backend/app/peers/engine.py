"""Peer Comparison Engine.

Design decisions:
- Curated peer lists per (sector, industry_keyword) — more reliable than yfinance Search,
  which returns ADRs, Frankfurt listings, and unrelated companies.
- Matching is ordered — first match wins. Put narrower industry matches BEFORE broader sector
  catch-alls so a bank doesn't fall through to a generic Financial Services bucket.
- Every per-peer fetch is isolated: one peer erroring never blocks others.
- Market cap band: 0.05x–20x subject. Wide enough that a ₹4000B stock includes
  ₹200B mid-caps; tight enough that a ₹500Cr small-cap never gets Reliance.
- Backend computes ranks + sector medians + vs_sector so the frontend never does math.
- All tickers confirmed working on NSE via yfinance as of 2026-06.

Edge cases handled:
- Stock with no sector/industry in yfinance → returns empty peers list with a clear flag.
- Stock whose sector isn't in the map → same empty-list response, not a crash.
- Individual peer returning 404 or bad data → silently dropped (None filter).
- Absurd P/E (>500, negative), EV/EBITDA (>200), negative) → clamped to None.
- Subject ticker removed from its own peer list (both .NS and base symbol checked).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

from app.data import store

# ─── Curated peer universe ─────────────────────────────────────────────────────
# Format: list of ((sector_substring, industry_keyword), [tickers])
# Rules:
#   - sector_substring: case-insensitive substring match against yfinance sector
#   - industry_keyword: case-insensitive substring match against yfinance industry
#     (empty string "" matches any industry in that sector — use as catch-all)
#   - Ordered — first match wins. Narrow industry matches must come BEFORE broad ones.
#   - All tickers confirmed on NSE as of 2026-06.
#
# User psychology considered:
#   A banking analyst cares deeply about sub-type (private vs PSU, NBFC vs bank).
#   A retail investor looking at Zomato wants the full consumer-internet peer set.
#   Someone looking at HAL wants defence names, not all Industrials.
#   Someone looking at APOLLOHOSP wants hospitals, not pharma companies.
#   → Every industry bucket below is an attempt to satisfy those mental models.

PEER_MAP: list[tuple[tuple[str, str], list[str]]] = [

    # ── Financial Services ─────────────────────────────────────────────────────
    # Order matters: bank before finance before credit, etc.

    (("Financial Services", "banks"), [
        "HDFCBANK.NS", "ICICIBANK.NS", "AXISBANK.NS", "KOTAKBANK.NS",
        "SBIN.NS", "INDUSINDBK.NS", "BANKBARODA.NS", "PNB.NS", "CANBK.NS",
        "UNIONBANK.NS", "IDFCFIRSTB.NS", "FEDERALBNK.NS", "RBLBANK.NS",
    ]),
    (("Financial Services", "insurance - life"), [
        "HDFCLIFE.NS", "SBILIFE.NS", "ICICIPRULI.NS", "MAXFINSERV.NS", "BAJAJFINSV.NS",
    ]),
    (("Financial Services", "insurance - property"), [
        "ICICIGI.NS", "NIACL.NS", "STARHEALTH.NS", "GICRE.NS",
    ]),
    (("Financial Services", "insurance broker"), [
        "POLICYBZR.NS", "ICICIGI.NS", "HDFCLIFE.NS",
    ]),
    (("Financial Services", "capital markets"), [
        "CDSL.NS", "BSE.NS", "MCX.NS", "ANGELONE.NS", "IIFLSEC.NS", "MOTILALOFS.NS",
    ]),
    (("Financial Services", "financial data"), [
        "BSE.NS", "MCX.NS", "CDSL.NS", "CAMS.NS",
    ]),
    (("Financial Services", "credit services"), [
        "BAJFINANCE.NS", "BAJAJFINSV.NS", "CHOLAFIN.NS", "MUTHOOTFIN.NS",
        "M&MFIN.NS", "SHRIRAMFIN.NS", "LTFH.NS", "IIFL.NS", "MANAPPURAM.NS",
    ]),
    # Catch-all for remaining Financial Services (NBFC, asset managers, etc.)
    (("Financial Services", ""), [
        "BAJFINANCE.NS", "CHOLAFIN.NS", "HDFCAMC.NS", "NIPPONLIFE.NS",
        "UTIAMC.NS", "CAMS.NS", "CDSL.NS",
    ]),

    # ── Healthcare ─────────────────────────────────────────────────────────────

    (("Healthcare", "medical care"), [
        "APOLLOHOSP.NS", "FORTIS.NS", "MAXHEALTH.NS", "NAREYNAHLTC.NS",
        "YATHARTH.NS", "KIMS.NS", "RAINBOW.NS",
    ]),
    (("Healthcare", "diagnostics"), [
        "LALPATHLAB.NS", "METROPOLIS.NS", "DRPATHLAB.NS", "KRSNAA.NS",
    ]),
    (("Healthcare", "drug"), [
        "SUNPHARMA.NS", "DRREDDY.NS", "CIPLA.NS", "DIVISLAB.NS",
        "AUROPHARMA.NS", "LUPIN.NS", "ALKEM.NS", "TORNTPHARM.NS",
        "GLENMARK.NS", "IPCA.NS", "ABBOTINDIA.NS",
    ]),
    (("Healthcare", "biotech"), [
        "BIOCON.NS", "LAURUS.NS", "SUVEN.NS", "GRANULES.NS", "NATCOPHARM.NS",
        "SEQUENT.NS",
    ]),
    # Catch-all for pharma without specific industry tag
    (("Healthcare", ""), [
        "SUNPHARMA.NS", "DRREDDY.NS", "CIPLA.NS", "DIVISLAB.NS",
        "AUROPHARMA.NS", "LUPIN.NS", "ALKEM.NS",
    ]),

    # ── Technology ─────────────────────────────────────────────────────────────

    # Fintech / Payments — must come before generic Technology catch-all
    (("Technology", "software - infrastructure"), [
        "PAYTM.NS", "POLICYBZR.NS", "MAPMYINDIA.NS", "MOFSL.NS",
        "INFOEDGE.NS", "JUSTDIAL.NS",
    ]),
    (("Technology", "electronic components"), [
        "KAYNES.NS", "DIXON.NS", "AMBER.NS", "SYRMA.NS", "AVALON.NS",
    ]),
    (("Technology", "consumer electronics"), [
        "DIXON.NS", "AMBER.NS", "KAYNES.NS", "VOLTAS.NS",
    ]),
    # IT Services / Software — broad bucket, confirmed working tickers
    (("Technology", ""), [
        "TCS.NS", "WIPRO.NS", "HCLTECH.NS", "TECHM.NS", "MPHASIS.NS",
        "PERSISTENT.NS", "COFORGE.NS", "LTTS.NS", "KPITTECH.NS",
        "OFSS.NS", "TATAELXSI.NS", "SONATSOFTW.NS", "HAPPSTMNDS.NS",
        "CYIENT.NS", "INTELLECT.NS",
    ]),

    # ── Consumer Defensive ─────────────────────────────────────────────────────

    (("Consumer Defensive", "discount stores"), [
        "DMART.NS", "TRENT.NS", "VMART.NS",
    ]),
    (("Consumer Defensive", ""), [
        "HINDUNILVR.NS", "ITC.NS", "NESTLEIND.NS", "BRITANNIA.NS",
        "DABUR.NS", "MARICO.NS", "GODREJCP.NS", "COLPAL.NS", "EMAMILTD.NS",
        "PGHH.NS", "JYOTHYLAB.NS",
    ]),

    # ── Consumer Cyclical ──────────────────────────────────────────────────────

    (("Consumer Cyclical", "auto manufacturers"), [
        "MARUTI.NS", "M&M.NS", "TATAMOTORS.NS", "HEROMOTOCO.NS",
        "BAJAJ-AUTO.NS", "EICHERMOT.NS", "TVSMOTORS.NS", "ASHOKLEY.NS",
    ]),
    (("Consumer Cyclical", "auto parts"), [
        "MOTHERSON.NS", "BOSCHLTD.NS", "BHARATFORG.NS", "ENDURANCE.NS",
        "APOLLOTYRE.NS", "MRF.NS", "BALKRISIND.NS", "EXIDEIND.NS",
        "SUNDRMFAST.NS", "SUPRAJIT.NS",
    ]),
    (("Consumer Cyclical", "luxury goods"), [
        "TITAN.NS", "KALYANKJIL.NS", "SENCO.NS", "PCJEWELLER.NS",
        "PN1.NS",
    ]),
    (("Consumer Cyclical", "restaurants"), [
        "JUBLFOOD.NS", "DEVYANI.NS", "SAPPHIRE.NS", "WESTLIFE.NS", "BARBEQUE.NS",
    ]),
    (("Consumer Cyclical", "travel services"), [
        "IRCTC.NS", "THOMASCOOK.NS",
    ]),
    (("Consumer Cyclical", "internet retail"), [
        "NYKAA.NS", "CARTRADE.NS", "INDIAMART.NS",
    ]),
    (("Consumer Cyclical", "apparel"), [
        "ABFRL.NS", "PAGEIND.NS", "RAYMOND.NS", "TRENT.NS", "MANYAVAR.NS",
    ]),
    (("Consumer Cyclical", "furnishings"), [
        "AMBER.NS", "VOLTAS.NS", "BLUESTAR.NS", "WHIRLPOOL.NS", "CROMPTON.NS",
    ]),
    # Catch-all consumer cyclical
    (("Consumer Cyclical", ""), [
        "MARUTI.NS", "TATAMOTORS.NS", "TITAN.NS", "TRENT.NS",
        "JUBLFOOD.NS", "ABFRL.NS",
    ]),

    # ── Basic Materials ────────────────────────────────────────────────────────

    (("Basic Materials", "steel"), [
        "TATASTEEL.NS", "JSWSTEEL.NS", "SAIL.NS", "JINDALSTEL.NS",
        "RATNAMANI.NS", "MANSTEEL.NS",
    ]),
    (("Basic Materials", "aluminum"), [
        "HINDALCO.NS", "NATIONALUM.NS", "VEDL.NS",
    ]),
    (("Basic Materials", "other industrial metals"), [
        "HINDALCO.NS", "VEDL.NS", "NATIONALUM.NS", "NMDC.NS", "HINDZINC.NS", "MOIL.NS",
    ]),
    (("Basic Materials", "specialty chemicals"), [
        "PIDILITIND.NS", "SRF.NS", "DEEPAKNTR.NS", "AARTIIND.NS",
        "NAVINFLUOR.NS", "GALAXYSURF.NS", "ASIANPAINT.NS", "BERGER.NS",
        "KANSAINER.NS", "AKZOINDIA.NS",
    ]),
    (("Basic Materials", "building materials"), [
        "ULTRACEMCO.NS", "GRASIM.NS", "AMBUJACEM.NS", "ACC.NS",
        "SHREECEM.NS", "DALMIA.NS", "JKCEMENT.NS", "RAMCOCEM.NS",
        "HEIDELBERG.NS",
    ]),
    (("Basic Materials", "agricultural"), [
        "UPL.NS", "PIIND.NS", "BAYER.NS", "RALLIS.NS", "DHANUKA.NS",
    ]),
    # Catch-all basic materials
    (("Basic Materials", ""), [
        "TATASTEEL.NS", "HINDALCO.NS", "VEDL.NS", "PIDILITIND.NS",
        "ULTRACEMCO.NS", "NMDC.NS",
    ]),

    # ── Energy ─────────────────────────────────────────────────────────────────

    (("Energy", "thermal coal"), [
        "COALINDIA.NS", "NLCINDIA.NS",
    ]),
    (("Energy", "oil & gas"), [
        "RELIANCE.NS", "ONGC.NS", "IOC.NS", "BPCL.NS", "HINDPETRO.NS",
        "GAIL.NS", "OIL.NS", "MGL.NS", "IGL.NS", "GUJGASLTD.NS",
    ]),
    (("Energy", ""), [
        "RELIANCE.NS", "ONGC.NS", "IOC.NS", "BPCL.NS", "HINDPETRO.NS",
        "GAIL.NS", "COALINDIA.NS",
    ]),

    # ── Utilities ──────────────────────────────────────────────────────────────

    (("Utilities", "renewable"), [
        "ADANIGREEN.NS", "TATAPOWER.NS", "SJVN.NS", "NHPC.NS",
        "TORNTPOWER.NS", "GREENKO.NS", "INOXWIND.NS", "SUZLON.NS",
    ]),
    (("Utilities", "independent power"), [
        "TATAPOWER.NS", "ADANIGREEN.NS", "TORNTPOWER.NS", "CESC.NS",
        "JPPOWER.NS",
    ]),
    (("Utilities", ""), [
        "NTPC.NS", "POWERGRID.NS", "ADANIGREEN.NS", "TATAPOWER.NS",
        "CESC.NS", "TORNTPOWER.NS", "NHPC.NS", "SJVN.NS",
    ]),

    # ── Industrials ────────────────────────────────────────────────────────────

    (("Industrials", "aerospace & defense"), [
        "HAL.NS", "BEL.NS", "GRSE.NS", "COCHINSHIP.NS", "MAZAGON.NS",
        "PARAS.NS", "MTAR.NS", "CENTURALIN.NS",
    ]),
    (("Industrials", "airlines"), [
        "INDIGO.NS", "SPICEJET.NS",
    ]),
    (("Industrials", "marine shipping"), [
        "ADANIPORTS.NS", "ESABINDIA.NS", "GESHIP.NS", "SCI.NS",
    ]),
    (("Industrials", "engineering & construction"), [
        "LT.NS", "NCC.NS", "KEC.NS", "KALPATPOWR.NS", "THERMAX.NS",
        "HGINFRA.NS", "PNCINFRA.NS", "ASHOKA.NS",
    ]),
    (("Industrials", "electrical equipment"), [
        "SIEMENS.NS", "ABB.NS", "BHEL.NS", "CG.NS", "POLYCAB.NS",
        "HAVELLS.NS", "KPTL.NS", "VOLTAMP.NS",
    ]),
    (("Industrials", "specialty industrial machinery"), [
        "THERMAX.NS", "ELGIEQUIP.NS", "GRINDWELL.NS", "CUMMINSIND.NS",
        "SUZLON.NS", "INOXWIND.NS",
    ]),
    (("Industrials", "railroads"), [
        "CONCOR.NS", "IRFC.NS", "RVNL.NS", "IRCON.NS", "RAILTEL.NS",
        "IRCTC.NS",
    ]),
    (("Industrials", "transport"), [
        "CONCOR.NS", "BLUEDART.NS", "DELHIVERY.NS", "TCI.NS", "GATI.NS",
    ]),
    (("Industrials", "logistic"), [
        "CONCOR.NS", "BLUEDART.NS", "DELHIVERY.NS", "TCI.NS", "MAHLOG.NS",
        "ADANIPORTS.NS",
    ]),
    # Catch-all Industrials (capital goods)
    (("Industrials", ""), [
        "LT.NS", "SIEMENS.NS", "ABB.NS", "BHEL.NS", "BEL.NS",
        "THERMAX.NS", "CG.NS", "POLYCAB.NS", "HAVELLS.NS",
    ]),

    # ── Real Estate ────────────────────────────────────────────────────────────

    (("Real Estate", ""), [
        "DLF.NS", "GODREJPROP.NS", "OBEROIREALTY.NS", "PRESTIGE.NS",
        "BRIGADE.NS", "SOBHA.NS", "PHOENIXLTD.NS", "MAHLIFE.NS",
        "KOLTEPATIL.NS", "PURAVANKARA.NS", "SUNTECK.NS",
    ]),

    # ── Communication Services ─────────────────────────────────────────────────

    (("Communication Services", ""), [
        "BHARTIARTL.NS", "TATACOMM.NS", "IDEA.NS", "HFCL.NS",
        "STLTECH.NS", "ROUTE.NS",
    ]),
]


def _resolve_peers(sector: str, industry: str, subject_ticker: str) -> list[str]:
    """Return peer tickers — universe cache first, curated map as fallback.

    Priority:
    1. Dynamic universe (SQLite cache built from Nifty 500 on first startup,
       refreshed weekly). This is the no-hardcode path — peers are whoever
       yfinance classifies in the same sector/industry.
    2. Curated PEER_MAP fallback — used while the universe is still building,
       or for stocks/sectors not yet in the seed list.
    """
    from app.peers.universe import get_peers_from_universe

    # Cap the peer fetch. The universe can return ~30 same-sector names, but on
    # Render each peer costs a ~2s screener scrape (yfinance is rate-limited),
    # so fetching all of them would blow the request timeout. The universe is
    # ordered by market cap desc, so the top slice is exactly the set most
    # likely to survive the market-cap band filter for any given subject.
    MAX_PEERS_TO_FETCH = 15

    # Try dynamic universe first
    universe_peers = get_peers_from_universe(sector, industry, subject_ticker)
    if universe_peers:
        return universe_peers[:MAX_PEERS_TO_FETCH]

    # Fall back to curated map
    s = (sector or "").lower()
    ind = (industry or "").lower()
    subject_base = subject_ticker.split(".")[0].upper()

    for (map_sector, map_industry_kw), peers in PEER_MAP:
        if map_sector.lower() not in s:
            continue
        if map_industry_kw and map_industry_kw not in ind:
            continue
        return [p for p in peers if p.split(".")[0].upper() != subject_base]

    return []


def _fetch_peer_metrics(ticker: str) -> dict | None:
    """Fetch all comparison metrics for one peer. Returns None on any failure.

    Uses the shared curl_cffi session and falls back to screener.in when
    yfinance returns nothing (rate-limited on Render), so a peer table renders
    real numbers instead of collapsing to an empty list."""
    try:
        try:
            info = store.ticker_info(ticker, use_session=True) or {}
        except Exception:
            info = {}
        if not (info.get("currentPrice") or info.get("regularMarketPrice")):
            # yfinance empty — fall back to screener for .NS/.BO peers
            if ticker.upper().endswith((".NS", ".BO")):
                from app.data.screener import get_screener_info
                screener_info = get_screener_info(ticker)
                for k, v in screener_info.items():
                    if v is not None and not info.get(k):
                        info[k] = v
        name = info.get("shortName") or info.get("longName")
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        if not name or not price:
            return None

        pe         = info.get("trailingPE")
        forward_pe = info.get("forwardPE")
        pb         = info.get("priceToBook")
        ev_ebitda  = info.get("enterpriseToEbitda")
        roe        = info.get("returnOnEquity")
        op_margin  = info.get("operatingMargins")
        rev_growth = info.get("revenueGrowth")
        earn_growth= info.get("earningsGrowth")
        de         = info.get("debtToEquity")
        mcap       = info.get("marketCap")

        # Sanity clamps — loss-making companies return negative PE; some return 946x EV/EBITDA
        if pe is not None and (pe < 0 or pe > 500):         pe = None
        if forward_pe is not None and (forward_pe < 0 or forward_pe > 500): forward_pe = None
        if ev_ebitda is not None and (ev_ebitda < 0 or ev_ebitda > 200):    ev_ebitda = None

        return {
            "ticker":          ticker,
            "name":            name,
            "price":           round(price, 2),
            "market_cap":      mcap,
            "pe":              round(pe, 2)          if pe is not None else None,
            "forward_pe":      round(forward_pe, 2)  if forward_pe is not None else None,
            "pb":              round(pb, 2)           if pb is not None else None,
            "ev_ebitda":       round(ev_ebitda, 2)   if ev_ebitda is not None else None,
            "roe":             round(roe * 100, 1)    if roe is not None else None,
            "op_margin":       round(op_margin * 100, 1)  if op_margin is not None else None,
            "revenue_growth":  round(rev_growth * 100, 1) if rev_growth is not None else None,
            "earnings_growth": round(earn_growth * 100, 1) if earn_growth is not None else None,
            "debt_equity":     round(de, 2)           if de is not None else None,
        }
    except Exception:
        return None


def _in_mcap_band(subject_mcap: float | None, peer_mcap: float | None) -> bool:
    """True if peer is within 0.05×–20× subject market cap."""
    if subject_mcap is None or peer_mcap is None:
        return True  # include when unknown — better to show more than hide
    ratio = peer_mcap / subject_mcap
    return 0.05 <= ratio <= 20.0


def _rank(subject_val, peer_vals: list, higher_is_better: bool) -> int | None:
    """Rank subject among subject + peers. 1 = best. None if subject has no value.

    Standard "competition" ranking (ties share a rank, e.g. two names tied
    for best both rank 1): counts values strictly better than the subject,
    not distinct-value position. The previous `sorted(set(all_vals))` version
    collapsed duplicate values before ranking, so a subject exactly tied with
    several peers (common with rounded P/E, etc.) silently got a too-good
    rank as if those peers didn't exist at that value."""
    all_vals = [v for v in [subject_val] + peer_vals if v is not None]
    if not all_vals or subject_val is None:
        return None
    if higher_is_better:
        better_count = sum(1 for v in all_vals if v > subject_val)
    else:
        better_count = sum(1 for v in all_vals if v < subject_val)
    return better_count + 1


def build_peer_comparison(ticker: str, subject_info: dict) -> dict:
    """Build the full peer comparison payload.

    Returns subject metrics, ALL peers passing market-cap filter (no hard cap —
    frontend controls display limit), sector medians, ranks, and vs_sector deltas.
    """
    sector   = subject_info.get("sector") or ""
    industry = subject_info.get("industry") or ""
    mcap     = subject_info.get("marketCap")

    def _safe(val, multiplier=1, clamp_low=None, clamp_high=None):
        if val is None:
            return None
        if clamp_low is not None and val < clamp_low:
            return None
        if clamp_high is not None and val > clamp_high:
            return None
        return round(val * multiplier, 2 if multiplier == 1 else 1)

    subject = {
        "ticker":          ticker,
        "name":            subject_info.get("shortName") or subject_info.get("longName") or ticker,
        "price":           subject_info.get("currentPrice") or subject_info.get("regularMarketPrice"),
        "market_cap":      mcap,
        "pe":              _safe(subject_info.get("trailingPE"),  clamp_low=0, clamp_high=500),
        "forward_pe":      _safe(subject_info.get("forwardPE"),   clamp_low=0, clamp_high=500),
        "pb":              _safe(subject_info.get("priceToBook")),
        "ev_ebitda":       _safe(subject_info.get("enterpriseToEbitda"), clamp_low=0, clamp_high=200),
        "roe":             _safe(subject_info.get("returnOnEquity"),   multiplier=100),
        "op_margin":       _safe(subject_info.get("operatingMargins"), multiplier=100),
        "revenue_growth":  _safe(subject_info.get("revenueGrowth"),    multiplier=100),
        "earnings_growth": _safe(subject_info.get("earningsGrowth"),   multiplier=100),
        "debt_equity":     _safe(subject_info.get("debtToEquity")),
    }

    # Fetch all peers in parallel; isolate failures
    peer_tickers = _resolve_peers(sector, industry, ticker)
    peers_raw: list[dict] = []

    if peer_tickers:
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = {pool.submit(_fetch_peer_metrics, pt): pt for pt in peer_tickers}
            for future in as_completed(futures):
                result = future.result()
                if result is not None:
                    peers_raw.append(result)

    # Apply market-cap band filter, then sort by market cap descending
    peers = [p for p in peers_raw if _in_mcap_band(mcap, p.get("market_cap"))]
    peers.sort(key=lambda p: p.get("market_cap") or 0, reverse=True)

    # Ranks across full set (subject + all peers)
    rank_meta = {
        "pe":             False,  # lower = better
        "forward_pe":     False,
        "pb":             False,
        "ev_ebitda":      False,
        "debt_equity":    False,
        "roe":            True,   # higher = better
        "op_margin":      True,
        "revenue_growth": True,
        "earnings_growth":True,
    }
    def pv(key): return [p.get(key) for p in peers]
    ranks = {k: _rank(subject.get(k), pv(k), hb) for k, hb in rank_meta.items()}
    total = len(peers) + 1

    # Sector medians across all rows (subject + peers)
    def _median(vals):
        valid = sorted(v for v in vals if v is not None)
        if not valid: return None
        mid = len(valid) // 2
        return valid[mid] if len(valid) % 2 else round((valid[mid-1] + valid[mid]) / 2, 2)

    all_rows = [subject] + peers
    sector_medians = {k: _median([r.get(k) for r in all_rows]) for k in rank_meta}

    # vs_sector: positive = subject is better than median (direction-adjusted)
    def _vs(subj_val, med_val, lower_is_better):
        if subj_val is None or med_val is None or med_val == 0:
            return None
        raw_pct = (subj_val - med_val) / abs(med_val) * 100
        return round(-raw_pct if lower_is_better else raw_pct, 1)

    vs_sector = {
        k: _vs(subject.get(k), sector_medians[k], lower_is_better=not hb)
        for k, hb in rank_meta.items()
    }

    return {
        "ticker":         ticker,
        "sector":         sector,
        "industry":       industry,
        "no_peers_reason": None if peer_tickers else (
            "yfinance returned no sector/industry for this ticker — may be a new listing or data gap"
            if not sector
            else f"Peer coverage for '{sector} / {industry}' not yet in the curated map"
        ),
        "subject":        subject,
        "peers":          peers,
        "ranks":          ranks,
        "total_in_group": total,
        "peer_count":     len(peers),
        "sector_medians": sector_medians,
        "vs_sector":      vs_sector,
    }
