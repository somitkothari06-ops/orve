"""Macro Context module — maps a stock's sector to relevant macro indicators,
fetches live data, and builds three scenario narratives (bear/base/bull).

Design principles:
- Every fetch is best-effort: a failed commodity price never crashes the endpoint
- Sector mapping is explicit, not ML-guessed: wrong macro indicators are worse than none
- Scenarios are qualitative + semi-quantitative: we describe direction and magnitude,
  never invent a price target
- NSE sector index data (P/E, P/B, 1D return) comes from the same allIndices API
  already used for macro reports — no new dependency
"""
from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from app.data import store

# ─── NSE sector index API (reuse existing infrastructure) ─────────────────────

NSE_ALL_INDICES_URL = "https://www.nseindia.com/api/allIndices"
NSE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json",
    "Referer": "https://www.nseindia.com/",
}

# ─── RBI repo rate ────────────────────────────────────────────────────────────
# There is no clean free live API for the policy rate, so it's a labelled
# constant surfaced with its "as of" date rather than a fake live tick. Update
# both values after each RBI MPC meeting (roughly every 2 months). Last set from
# the Jun 2026 MPC, which held the rate at 5.25%. Next MPC: 5-6 Aug 2026.
RBI_REPO_RATE = 5.25
RBI_REPO_RATE_AS_OF = "Jun 2026"


# ─── Sector → NSE index name mapping ─────────────────────────────────────────

SECTOR_TO_NSE_INDEX: dict[str, str] = {
    "Technology": "NIFTY IT",
    "Financial Services": "NIFTY FINANCIAL SERVICES",
    "Healthcare": "NIFTY PHARMA",
    "Consumer Defensive": "NIFTY FMCG",
    "Consumer Cyclical": "NIFTY CONSUMER DURABLES",
    "Industrials": "NIFTY INFRASTRUCTURE",
    "Energy": "NIFTY ENERGY",
    "Basic Materials": "NIFTY METAL",
    "Real Estate": "NIFTY REALTY",
    "Communication Services": "NIFTY MEDIA",
    "Utilities": "NIFTY INFRASTRUCTURE",
    "Transportation": "NIFTY TRANSPORTATION & LOGISTICS",
}

# ─── Sector → relevant macro indicators ──────────────────────────────────────

@dataclass
class MacroIndicatorDef:
    key: str
    label: str
    ticker: str          # yfinance symbol
    unit: str            # "₹", "%", "$/bbl", etc.
    direction_impact: str  # "positive" | "negative" | "mixed"
    impact_note: str     # one-line explanation of how this indicator affects the sector

SECTOR_INDICATORS: dict[str, list[MacroIndicatorDef]] = {
    "Technology": [
        MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "positive",
            "IT revenues are USD-denominated; a weaker rupee expands margins directly"),
        MacroIndicatorDef("nasdaq", "NASDAQ Composite", "^IXIC", "pts", "positive",
            "Global tech sentiment drives FII flows into Indian IT; NASDAQ leads by 1-2 quarters"),
        MacroIndicatorDef("us10y", "US 10Y Yield", "^TNX", "%", "negative",
            "Higher US rates compress tech multiples globally and reduce PE fund activity"),
    ],
    "Financial Services": [
        MacroIndicatorDef("rbi_rate", "RBI Repo Rate", None, "%", "negative",
            "Rate cuts expand NIM spreads and stimulate credit growth; hikes compress both"),
        MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "negative",
            "Rupee depreciation increases import inflation, pressuring RBI to hold rates higher"),
        MacroIndicatorDef("vix", "India VIX", "^INDIAVIX", "pts", "negative",
            "High volatility signals risk-off; FII outflows hit financials hardest"),
    ],
    "Healthcare": [
        MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "positive",
            "Pharma exports are USD-billed; rupee weakness is a direct margin tailwind"),
        MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "negative",
            "Crude is a key API (active pharmaceutical ingredient) solvent input cost"),
    ],
    "Consumer Defensive": [
        MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "negative",
            "Crude-derived packaging and logistics costs are the largest FMCG input variable"),
        MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "negative",
            "Import-dependent raw materials (palm oil, specialty chemicals) cost more with a weak rupee"),
        MacroIndicatorDef("gold", "Gold", "GC=F", "$/oz", "mixed",
            "Gold price correlates with rural income sentiment; high gold → rural wealth → volume growth"),
    ],
    "Consumer Cyclical": [
        MacroIndicatorDef("rbi_rate", "RBI Repo Rate", None, "%", "negative",
            "Consumer loans fund discretionary purchases; rate cuts directly stimulate volumes"),
        MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "negative",
            "Fuel costs affect consumer wallet and logistics; input cost for many durables"),
    ],
    "Industrials": [
        MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "negative",
            "Energy and logistics are the two largest operating cost lines for industrials"),
        MacroIndicatorDef("rbi_rate", "RBI Repo Rate", None, "%", "negative",
            "Lower rates reduce capex financing cost and stimulate infrastructure investment"),
        MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "mixed",
            "Exporters benefit; import-dependent manufacturers face higher input costs"),
    ],
    "Transportation": [
        MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "negative",
            "Fuel is the single largest operating cost for transport businesses"),
        MacroIndicatorDef("rbi_rate", "RBI Repo Rate", None, "%", "negative",
            "Fleet expansion is capex-intensive; lower rates reduce financing burden"),
        MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "mixed",
            "EXIM cargo volumes (and thus demand for rail/port logistics) move with trade flows"),
    ],
    "Energy": [
        MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "positive",
            "Revenue and EBITDA directly track crude realisation prices"),
        MacroIndicatorDef("natgas", "Natural Gas", "NG=F", "$/MMBtu", "positive",
            "Gas prices drive upstream realisation for gas-heavy E&P companies"),
        MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "positive",
            "Energy exports are dollar-priced; rupee depreciation inflates INR revenues"),
    ],
    "Basic Materials": [
        MacroIndicatorDef("copper", "Copper (LME proxy)", "HG=F", "$/lb", "positive",
            "Copper is the global economic bellwether; higher prices signal industrial demand"),
        MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "negative",
            "Energy is a major input cost in smelting and chemical manufacturing"),
        MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "mixed",
            "Metal exporters gain from a weak rupee; importers of coking coal lose"),
    ],
    "Real Estate": [
        MacroIndicatorDef("rbi_rate", "RBI Repo Rate", None, "%", "negative",
            "Home loan EMIs move directly with repo rate; cuts unlock latent demand"),
        MacroIndicatorDef("us10y", "US 10Y Yield", "^TNX", "%", "negative",
            "Global rates set the floor for real estate cap rates and REIT valuations"),
    ],
    "Communication Services": [
        MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "mixed",
            "Digital media advertising budgets correlate with overall economic sentiment"),
        MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "negative",
            "Distribution and content delivery costs track energy prices"),
    ],
    "Utilities": [
        MacroIndicatorDef("rbi_rate", "RBI Repo Rate", None, "%", "negative",
            "Utilities are capital-intensive and rate-sensitive; rate cuts lower WACC directly"),
        MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "negative",
            "Fuel-based generation cost varies with crude; hits thermal power margins"),
    ],
}

# Fallback for unmapped sectors
DEFAULT_INDICATORS = [
    MacroIndicatorDef("usdinr", "USD / INR", "USDINR=X", "₹", "mixed",
        "Currency movements affect import costs and export competitiveness"),
    MacroIndicatorDef("rbi_rate", "RBI Repo Rate", None, "%", "negative",
        "Interest rates affect cost of capital and consumer spending"),
    MacroIndicatorDef("crude", "Crude Oil (WTI)", "CL=F", "$/bbl", "negative",
        "Energy costs feed into most sectors as a direct or indirect input"),
]


# ─── Scenario definitions per sector ─────────────────────────────────────────

SECTOR_SCENARIOS: dict[str, dict] = {
    "Technology": {
        "bear": {
            "title": "USD weakens, US rates stay high",
            "assumptions": "INR appreciates to ₹82-84/USD; US 10Y holds above 4.5%; NASDAQ corrects 10%+",
            "implication": "Revenue hedges unwind, FII flows reverse, and tech multiples compress. Margin expansion narrative breaks.",
        },
        "base": {
            "title": "Stable macro, steady demand",
            "assumptions": "INR at ₹84-87/USD; US rates gradually easing; BFSI + cloud spending holds",
            "implication": "Steady 8-12% revenue growth with modest margin improvement. Re-rating requires deal wins.",
        },
        "bull": {
            "title": "USD strengthens, AI spend accelerates",
            "assumptions": "INR at ₹88-92/USD; US Fed cuts; GenAI deal velocity spikes",
            "implication": "Currency tailwind adds 200-300bps to margins. Deal pipeline converts faster. PE re-rating likely.",
        },
    },
    "Industrials": {
        "bear": {
            "title": "Crude spike + rate hike cycle",
            "assumptions": "Crude above $90/bbl; RBI hikes 50bps; Govt capex slips on fiscal consolidation",
            "implication": "Operating cost pressure and higher financing costs squeeze margins. Order book conversion slows.",
        },
        "base": {
            "title": "Stable crude, steady infra push",
            "assumptions": "Crude at $70-80/bbl; RBI on hold; govt capex at ₹10-11L Cr",
            "implication": "Steady demand from infrastructure spending. Margins recover as input costs stabilise.",
        },
        "bull": {
            "title": "Rate cuts + infra supercycle",
            "assumptions": "Crude below $65/bbl; RBI cuts 75bps; PLI + NIP execution accelerates",
            "implication": "Double tailwind: lower costs and higher order flow. Valuation re-rating for capital goods.",
        },
    },
    "Transportation": {
        "bear": {
            "title": "Fuel spike + trade slowdown",
            "assumptions": "Crude above $90/bbl; global trade volumes contract; INR weakens further",
            "implication": "Fuel costs consume margin gains. Volume growth stalls. EBITDA compression likely.",
        },
        "base": {
            "title": "Stable crude, steady EXIM volumes",
            "assumptions": "Crude at $65-80/bbl; rail freight volumes grow 5-7% YoY; capex on track",
            "implication": "Margin stability with incremental volume growth. Earnings grow in line with capacity additions.",
        },
        "bull": {
            "title": "Cheap crude + logistics upcycle",
            "assumptions": "Crude below $60/bbl; EXIM cargo grows 10%+; dedicated freight corridor fully operational",
            "implication": "Fuel cost savings flow directly to EBITDA. Volume upside from modal shift to rail.",
        },
    },
    "Financial Services": {
        "bear": {
            "title": "Rate hikes + credit stress",
            "assumptions": "RBI hikes 50bps; NPA cycle turns; FII sell-off in financials",
            "implication": "NIM compression, rising provisions, and multiple contraction — a triple hit on earnings.",
        },
        "base": {
            "title": "Gradual easing, stable credit quality",
            "assumptions": "RBI cuts 25-50bps over 12 months; credit growth at 12-14%; NPAs stable",
            "implication": "NIM holds, volume growth sustains. Re-rating requires sustained asset quality improvement.",
        },
        "bull": {
            "title": "Rate cut cycle + credit boom",
            "assumptions": "RBI cuts 100bps; retail credit accelerates; FII flows return",
            "implication": "NIM expansion, strong loan growth, and PE re-rating. Classic bull case for financials.",
        },
    },
    "Healthcare": {
        "bear": {
            "title": "USD weakens + US FDA pressure",
            "assumptions": "INR at ₹82-84; US FDA import alerts rise; domestic pricing under NPC pressure",
            "implication": "Export margin headwind plus potential volume hit if US approvals are delayed.",
        },
        "base": {
            "title": "Stable USD, steady US generic runway",
            "assumptions": "INR at ₹84-87; ANDA approvals continue; domestic market grows 8-10%",
            "implication": "Steady earnings with US generics as growth driver. Re-rating needs a blockbuster launch.",
        },
        "bull": {
            "title": "Weak INR + complex generic approvals",
            "assumptions": "INR at ₹89-92; complex/specialty generics approved; biosimilar pipeline materialises",
            "implication": "Currency tailwind compounds with product mix improvement. Significant margin re-rating.",
        },
    },
    "Energy": {
        "bear": {
            "title": "Crude collapses on demand destruction",
            "assumptions": "Brent below $60; OPEC+ fractures; global recession hits demand",
            "implication": "Realisation drops, upstream profitability collapses. Downstream marketing margins may partially offset.",
        },
        "base": {
            "title": "Crude range-bound, steady downstream",
            "assumptions": "Brent at $70-85; OPEC+ holds discipline; refining margins stable",
            "implication": "Steady earnings with moderate capital return. No rerating without production growth catalyst.",
        },
        "bull": {
            "title": "Supply shock drives crude spike",
            "assumptions": "Brent above $90; Middle East tensions; OPEC+ cuts deeper",
            "implication": "Upstream profitability surges. E&P assets re-rate. Refining margin compression is the offset.",
        },
    },
    "Consumer Defensive": {
        "bear": {
            "title": "Input cost spike + rural stress",
            "assumptions": "Crude above $85; palm oil elevated; rural wage growth stalls below CPI",
            "implication": "Gross margin compression forces price hikes; volume elasticity punishes demand.",
        },
        "base": {
            "title": "Commodity normalisation, rural recovery",
            "assumptions": "Crude at $65-80; palm oil normalises; rural income grows 5-7%",
            "implication": "Margin recovery + volume growth. Classic FMCG re-rating on earnings consistency.",
        },
        "bull": {
            "title": "Input deflation + premiumisation",
            "assumptions": "Crude below $65; agri commodities benign; premiumisation accelerates post-election",
            "implication": "Gross margin expansion meets volume growth. Premium mix drives ASP uplift — earnings beat.",
        },
    },
    "Basic Materials": {
        "bear": {
            "title": "China slowdown crushes metals",
            "assumptions": "China PMI below 50 for 3+ months; LME copper below $8,000/T; coal elevated",
            "implication": "Realisation falls while energy input costs stay high — margin squeeze on both sides.",
        },
        "base": {
            "title": "Stable China, domestic infra demand",
            "assumptions": "China stabilises; Indian infra spend drives domestic steel/aluminium demand",
            "implication": "Domestic demand offsets export weakness. Earnings stable, no significant re-rating.",
        },
        "bull": {
            "title": "China stimulus + commodity supercycle",
            "assumptions": "China stimulates construction; green energy capex drives copper/aluminium demand",
            "implication": "Commodity price upside flows to EBITDA with operating leverage. Significant re-rating.",
        },
    },
}

DEFAULT_SCENARIOS = {
    "bear": {
        "title": "Risk-off macro environment",
        "assumptions": "Rising rates, currency depreciation, commodity price spikes",
        "implication": "Higher cost of capital compresses valuations; earnings face input cost pressure.",
    },
    "base": {
        "title": "Steady macro, gradual normalisation",
        "assumptions": "RBI on hold or mild easing; crude range-bound; INR stable",
        "implication": "Earnings grow in line with business fundamentals. Re-rating needs a catalyst.",
    },
    "bull": {
        "title": "Rate cut cycle, benign commodities",
        "assumptions": "RBI cuts 75-100bps; crude below $70; INR stable to appreciating",
        "implication": "Lower cost of capital and input costs both expand margins. Valuation upside.",
    },
}


# ─── Data fetching ────────────────────────────────────────────────────────────

def _fetch_all_nse_indices() -> dict[str, dict]:
    """Fetch all NSE index data. Returns empty dict on any failure."""
    try:
        req = urllib.request.Request(NSE_ALL_INDICES_URL, headers=NSE_HEADERS)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
        return {
            row["index"]: {
                "level": float(row["last"]) if row.get("last") else None,
                "change_pct": float(row.get("percentChange", 0)),
                "pe": float(row["pe"]) if row.get("pe") not in (None, "", "0") else None,
                "pb": float(row["pb"]) if row.get("pb") not in (None, "", "0") else None,
            }
            for row in data.get("data", [])
            if row.get("index")
        }
    except Exception:
        return {}


def _fetch_yf_price(ticker_sym: str) -> tuple[float | None, float | None]:
    """Returns (current_price, 1D change %) for a market-data symbol."""
    try:
        hist = store.price_history(ticker_sym, "5d", use_session=False)
        if hist.empty:
            return None, None
        price = float(hist["Close"].iloc[-1])
        change_pct = None
        if len(hist) >= 2:
            prev = float(hist["Close"].iloc[-2])
            change_pct = round((price / prev - 1) * 100, 2) if prev > 0 else None
        return round(price, 2), change_pct
    except Exception:
        return None, None


# ─── Main builder ─────────────────────────────────────────────────────────────

def build_macro_context(
    ticker: str,
    sector: str | None,
    industry: str | None,
    rbi_rate: float = RBI_REPO_RATE,
) -> dict:
    """Build the full macro context payload for a stock.

    Returns a dict with:
      - sector_index: NSE sector index snapshot
      - nifty50: benchmark snapshot
      - indicators: list of live macro indicator readings
      - scenarios: bear/base/bull with sector-specific implications
      - as_of: timestamp
    """
    as_of = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M IST")

    # Resolve sector (yfinance uses full names like "Technology", "Industrials")
    resolved_sector = sector or ""

    # Special-case Transportation/Railroads under Industrials yfinance sector
    nse_index_name = SECTOR_TO_NSE_INDEX.get(resolved_sector)
    if not nse_index_name and industry:
        ind_lower = (industry or "").lower()
        if any(k in ind_lower for k in ["railroad", "transport", "logistics", "freight", "shipping"]):
            nse_index_name = "NIFTY TRANSPORTATION & LOGISTICS"
        elif any(k in ind_lower for k in ["bank", "nbfc", "finance", "insurance"]):
            nse_index_name = "NIFTY FINANCIAL SERVICES"
        elif "pharma" in ind_lower or "biotech" in ind_lower:
            nse_index_name = "NIFTY PHARMA"
        elif "software" in ind_lower or "it service" in ind_lower:
            nse_index_name = "NIFTY IT"

    # Fetch all NSE index data once
    all_nse = _fetch_all_nse_indices()

    # Sector index
    sector_index = None
    if nse_index_name and nse_index_name in all_nse:
        d = all_nse[nse_index_name]
        sector_index = {
            "name": nse_index_name,
            "level": d["level"],
            "change_pct": d["change_pct"],
            "pe": d["pe"],
            "pb": d["pb"],
        }

    # Nifty 50 benchmark
    nifty50_raw = all_nse.get("NIFTY 50", {})
    nifty50 = {
        "level": nifty50_raw.get("level"),
        "change_pct": nifty50_raw.get("change_pct"),
        "pe": nifty50_raw.get("pe"),
        "pb": nifty50_raw.get("pb"),
    }

    # Resolve indicator definitions for this sector
    indicator_defs = SECTOR_INDICATORS.get(resolved_sector)
    if not indicator_defs:
        # Try industry-based lookup
        if industry:
            ind_lower = industry.lower()
            if any(k in ind_lower for k in ["railroad", "transport", "logistics"]):
                indicator_defs = SECTOR_INDICATORS.get("Transportation")
            elif "software" in ind_lower or "it service" in ind_lower:
                indicator_defs = SECTOR_INDICATORS.get("Technology")
        indicator_defs = indicator_defs or DEFAULT_INDICATORS

    # Fetch live values
    indicators = []
    for defn in indicator_defs:
        if defn.ticker is None:
            # Policy rate — a labelled reference value, not a live tick. Surface
            # the "as of" date so the UI never presents it as real-time data.
            indicators.append({
                "key": defn.key,
                "label": f"{defn.label} (as of {RBI_REPO_RATE_AS_OF})",
                "value": rbi_rate,
                "change_pct": None,
                "unit": defn.unit,
                "direction_impact": defn.direction_impact,
                "impact_note": defn.impact_note,
            })
        else:
            price, change_pct = _fetch_yf_price(defn.ticker)
            indicators.append({
                "key": defn.key,
                "label": defn.label,
                "value": price,
                "change_pct": change_pct,
                "unit": defn.unit,
                "direction_impact": defn.direction_impact,
                "impact_note": defn.impact_note,
            })

    # Resolve scenarios
    scenarios = SECTOR_SCENARIOS.get(resolved_sector)
    if not scenarios and industry:
        ind_lower = industry.lower()
        if any(k in ind_lower for k in ["railroad", "transport", "logistics"]):
            scenarios = SECTOR_SCENARIOS.get("Transportation")
    scenarios = scenarios or DEFAULT_SCENARIOS

    # Sector vs Nifty relative performance context
    sector_vs_nifty = None
    if sector_index and sector_index.get("pe") and nifty50.get("pe"):
        premium_pct = round((sector_index["pe"] / nifty50["pe"] - 1) * 100, 1)
        sector_vs_nifty = {
            "pe_premium_pct": premium_pct,
            "label": (
                f"{nse_index_name} trades at a {abs(premium_pct):.1f}% "
                f"{'premium' if premium_pct > 0 else 'discount'} to Nifty 50 on P/E"
            ),
        }

    return {
        "ticker": ticker,
        "sector": resolved_sector,
        "industry": industry,
        "sector_index": sector_index,
        "nifty50": nifty50,
        "sector_vs_nifty": sector_vs_nifty,
        "indicators": indicators,
        "scenarios": scenarios,
        "as_of": as_of,
    }
