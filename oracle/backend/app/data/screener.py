"""Best-effort screener.in ingestion (ORVE roadmap Phase 3 §3).

screener.in has no public API. This module scrapes it for data yfinance
doesn't give cleanly for Indian stocks — shareholding trends (promoter/FII/DII)
and ROCE — and degrades gracefully: any fetch or parse failure returns a
result with everything missing, never a fabricated number. Caching (6h) and a
minimum 2-second gap between live requests keep this a light, infrequent
caller rather than a load generator.

All load-bearing figures are extracted with BeautifulSoup selectors against
specific table IDs (structured parsing), never by handing the page text to an
LLM. Per the IP rule, this module reads numeric financial/shareholding data
only — it never stores or reproduces any third-party prose/analysis.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

import dataclasses

from app.data.canonical import ReconciliationCheck, crore_to_rupees, reconcile
from app.data.contract import Datum, Unit, missing, promote_to_verified, third_party_datum
from app.db.models import ScreenerCache
from app.db.session import get_session

BASE_URL = "https://www.screener.in/company"
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
REQUEST_TIMEOUT_SECONDS = 15
MIN_REQUEST_GAP_SECONDS = 2.0
CACHE_TTL_HOURS = 6
FAILURE_CACHE_TTL_MINUTES = 15  # retry sooner after a failure than after a success

# Bump whenever the cached payload gains fields (financials_raw, sector, etc.).
# A cached entry with an older/absent _schema is treated as stale and re-fetched,
# so new fields populate immediately on deploy instead of waiting out the 6h TTL.
_SCHEMA_VERSION = 7

_last_request_at: float = 0.0
_NO_CACHE = object()


@dataclass
class ScreenerResult:
    promoter_holding_pct: Datum
    fii_holding_pct: Datum
    dii_holding_pct: Datum
    public_holding_pct: Datum
    roce_pct: Datum
    roe_pct: Datum
    shareholding_as_of: date | None
    fetch_failed: bool
    fetch_failed_reason: str | None = None
    # Fundamentals parsed from #top-ratios — used as yfinance info fallback
    fundamentals_raw: dict | None = None
    company_name: str | None = None
    # Financial statements from #profit-loss / #balance-sheet / #cash-flow
    financials_raw: dict | None = None

    def to_dict(self) -> dict:
        return {
            "_schema": _SCHEMA_VERSION,
            "promoter_holding_pct": self.promoter_holding_pct.to_dict(),
            "fii_holding_pct": self.fii_holding_pct.to_dict(),
            "dii_holding_pct": self.dii_holding_pct.to_dict(),
            "public_holding_pct": self.public_holding_pct.to_dict(),
            "roce_pct": self.roce_pct.to_dict(),
            "roe_pct": self.roe_pct.to_dict(),
            "fetch_failed": self.fetch_failed,
            "fetch_failed_reason": self.fetch_failed_reason,
            "fundamentals_raw": self.fundamentals_raw,
            "company_name": self.company_name,
            "financials_raw": self.financials_raw,
        }


def _failed_result(reason: str) -> ScreenerResult:
    today = date.today()
    blank = lambda label, unit=Unit.RATIO: missing(label, reason, unit, today)
    return ScreenerResult(blank("promoter_holding_pct"), blank("fii_holding_pct"), blank("dii_holding_pct"),
                          blank("public_holding_pct"), blank("roce_pct"), blank("roe_pct"),
                          shareholding_as_of=None, fetch_failed=True, fetch_failed_reason=reason)


# Known non-numeric noise screener.in cells legitimately contain. Anything
# else alphabetic in a cell means it is NOT a clean numeric figure — reject
# rather than silently strip-and-parse, which would treat injected/garbage
# text containing digits as a real number (data-integrity, not LLM injection,
# but the same "never trust embedded content as fact" principle applies).
_KNOWN_NOISE = re.compile(r"₹|cr\.?|%|,|\s", re.IGNORECASE)


def _to_float(text: str) -> float | None:
    """Parse a screener.in cell like '14.38%', '₹ 4,22,475 Cr.', '1,041' into
    a plain float. Returns None for empty, unparseable, or suspicious cells
    (anything with leftover letters after stripping known units) — never 0,
    and never a number coerced out of arbitrary text."""
    if not text:
        return None
    stripped_of_noise = _KNOWN_NOISE.sub("", text)
    if re.search(r"[A-Za-z]", stripped_of_noise):
        return None  # leftover letters -> not a clean number, refuse to guess
    cleaned = re.sub(r"[^\d.\-]", "", stripped_of_noise)
    if not cleaned or cleaned in {"-", "."}:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _strip_expand_marker(label: str) -> str:
    return label.replace("+", "").strip()


def parse_shareholding_history(soup: BeautifulSoup) -> dict:
    """Returns all quarters for each category: {label: [{period, value}, ...]}.
    Used by the Shareholding Pattern Tracker endpoint."""
    section = soup.select_one("#shareholding")
    if section is None:
        return {}
    table = section.select_one("table")
    if table is None:
        return {}
    rows = table.select("tr")
    if not rows:
        return {}

    header_cells = [c.get_text(" ", strip=True) for c in rows[0].select("td,th")]
    periods = header_cells[1:]  # e.g. ["Jun 2023", "Sep 2023", ...]

    history: dict[str, list] = {}
    for tr in rows[1:]:
        cells = [c.get_text(" ", strip=True) for c in tr.select("td,th")]
        if len(cells) < 2:
            continue
        label = _strip_expand_marker(cells[0])
        values = cells[1:]
        series = []
        for period, raw in zip(periods, values):
            val = _to_float(raw)
            if val is not None:
                series.append({"period": period, "value": round(val, 2)})
        if series:
            history[label] = series
    return history


def parse_shareholding_table(soup: BeautifulSoup) -> tuple[dict[str, float], str | None]:
    """Returns ({row_label: latest_value}, latest_period_label). Pure parsing
    function — no network — so it's unit-testable against a static fixture."""
    section = soup.select_one("#shareholding")
    if section is None:
        return {}, None
    table = section.select_one("table")
    if table is None:
        return {}, None

    rows = table.select("tr")
    if not rows:
        return {}, None

    header_cells = [c.get_text(" ", strip=True) for c in rows[0].select("td,th")]
    period_labels = header_cells[1:]
    latest_period = period_labels[-1] if period_labels else None

    out: dict[str, float] = {}
    for tr in rows[1:]:
        cells = [c.get_text(" ", strip=True) for c in tr.select("td,th")]
        if len(cells) < 2:
            continue
        label = _strip_expand_marker(cells[0])
        value = _to_float(cells[-1])
        if value is not None:
            out[label] = value
    return out, latest_period


def parse_top_ratios(soup: BeautifulSoup) -> dict[str, float]:
    """Returns {ratio_name: value} from the top quick-ratios block (ROCE,
    ROE, etc). Pure parsing function."""
    block = soup.select_one("#top-ratios")
    if block is None:
        return {}
    out: dict[str, float] = {}
    for li in block.select("li"):
        label_el = li.select_one(".name") or li
        value_el = li.select_one(".value, .number") or li
        label = label_el.get_text(" ", strip=True)
        # The label/value aren't always cleanly split into separate elements
        # across screener.in's markup versions; fall back to splitting the
        # full text on the last numeric run if needed.
        text = li.get_text(" ", strip=True)
        for key in ("ROCE", "ROE", "Stock P/E", "Market Cap", "Book Value", "Dividend Yield"):
            if text.startswith(key):
                out[key] = _to_float(text[len(key):])
    return out


def parse_top_ratios_extended(soup: BeautifulSoup) -> dict:
    """Parse all key-value pairs from #top-ratios into a flat dict.

    Returns keys: pe, market_cap_cr, current_price, book_value, eps_ttm,
    roe_pct, roce_pct, dividend_yield_pct, face_value, 52w_high, 52w_low.
    Any unparseable field is simply absent from the dict.
    """
    block = soup.select_one("#top-ratios")
    if block is None:
        return {}

    KEYS = [
        ("Market Cap",      "market_cap_cr"),
        ("Current Price",   "current_price"),
        ("High / Low",      "high_low"),      # special split
        ("Stock P/E",       "pe"),
        ("P/E",             "pe"),            # some pages use P/E
        ("Book Value",      "book_value"),
        ("Dividend Yield",  "dividend_yield_pct"),
        ("ROCE",            "roce_pct"),
        ("ROE",             "roe_pct"),
        ("Face Value",      "face_value"),
        ("EPS (TTM)",       "eps_ttm"),
        ("Earnings per share", "eps_ttm"),    # alternate label
    ]

    out: dict = {}
    for li in block.select("li"):
        text = li.get_text(" ", strip=True)
        for label, dest in KEYS:
            if text.startswith(label):
                raw = text[len(label):].strip()
                if dest == "high_low":
                    parts = raw.split("/")
                    if len(parts) == 2:
                        out["52w_high"] = _to_float(parts[0])
                        out["52w_low"] = _to_float(parts[1])
                elif dest not in out:  # first match wins (Stock P/E before P/E)
                    out[dest] = _to_float(raw)
                break
    return out


def parse_company_name(soup: BeautifulSoup) -> str | None:
    """Extract company name from screener.in page heading."""
    h1 = soup.select_one("h1")
    if h1:
        return h1.get_text(" ", strip=True).split("|")[0].strip() or None
    title = soup.title
    if title:
        return title.get_text(" ", strip=True).split("|")[0].strip() or None
    return None


# Sector/industry tags screener.in exposes in .company-links (unauthenticated).
# The first match in this ordered list wins for sector; industry is the next tag.
_SECTOR_TAGS = {
    "financial services": "Financial Services",
    "capital markets": "Financial Services",
    "stockbroking": "Financial Services",
    "nbfc": "Financial Services",
    "insurance": "Financial Services",
    "asset management": "Financial Services",
    "bank": "Financial Services",
    "technology": "Technology",
    "information technology": "Technology",
    "software": "Technology",
    "consumer": "Consumer Cyclical",
    "retail": "Consumer Cyclical",
    "textile": "Consumer Cyclical",
    "pharma": "Healthcare",
    "pharmaceutical": "Healthcare",
    "hospital": "Healthcare",
    "energy": "Energy",
    "oil": "Energy",
    "gas": "Energy",
    "chemicals": "Basic Materials",
    "cement": "Basic Materials",
    "metals": "Basic Materials",
    "steel": "Basic Materials",
    "auto": "Consumer Cyclical",
    "automobile": "Consumer Cyclical",
    "telecom": "Communication Services",
    "media": "Communication Services",
    "realty": "Real Estate",
    "real estate": "Real Estate",
    "infrastructure": "Industrials",
    "engineering": "Industrials",
    "power": "Utilities",
    "utilities": "Utilities",
    "fmcg": "Consumer Defensive",
    "food": "Consumer Defensive",
    "beverages": "Consumer Defensive",
}


# Index-membership links that follow the sector breadcrumb in #peers — used
# as a stop marker so we don't treat "BSE Sensex"/"Nifty 50" as an industry.
_INDEX_PREFIXES = ("bse", "nifty", "sensex", "s&p", "dollex")


def parse_sector_industry(soup: BeautifulSoup) -> tuple[str | None, str | None]:
    """Extract sector and industry from screener.in's classification breadcrumb.

    screener puts a sector breadcrumb in the #peers block, e.g.
    ['Energy', 'Oil, Gas & Consumable Fuels', 'Petroleum Products',
     'Refineries & Marketing', 'BSE Sensex', 'Nifty 50', ...]
    The leading links (before the index memberships) are the sector →
    sub-industry hierarchy. We map the broad end to yfinance-style sector
    naming and keep the most specific link as the industry label.

    Returns (sector, industry); both may be None.
    """
    links = [
        a.get_text(" ", strip=True)
        for a in soup.select("#peers a")
        if a.get_text(strip=True)
    ]
    breadcrumb: list[str] = []
    for t in links:
        tl = t.lower()
        if t.startswith("[") or tl == "show all":
            continue  # footnote markers / expander
        if any(tl.startswith(p) for p in _INDEX_PREFIXES):
            break  # reached index memberships — breadcrumb is done
        breadcrumb.append(t)

    if not breadcrumb:
        return None, None

    industry = breadcrumb[-1]  # most specific classification
    breadcrumb_text = " ".join(breadcrumb).lower()
    sector = None
    for keyword, mapped in _SECTOR_TAGS.items():
        if keyword in breadcrumb_text:
            sector = mapped
            break
    if sector is None:
        sector = breadcrumb[0]  # fall back to screener's own top-level label
    return sector, industry


def _parse_financial_table(soup: BeautifulSoup, section_id: str) -> dict[str, list[float | None]]:
    """Parse a screener.in financial table into a full time-series.

    Returns {row_label: [v_oldest, ..., v_latest]} where each value is in
    ₹ Crore (screener.in's native unit). The header row (period labels) is
    stored under the empty-string key "". Returns {} on any parse failure.
    """
    section = soup.select_one(section_id)
    if section is None:
        return {}
    table = section.select_one("table")
    if table is None:
        return {}

    out: dict[str, list] = {}
    for tr in table.select("tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.select("td,th")]
        if len(cells) < 2:
            continue
        label = _strip_expand_marker(cells[0]).rstrip("+").strip()
        values = cells[1:]
        if label == "":
            # Header row — period labels like ["Mar 2022", "Mar 2023", ...]
            out[""] = values
        else:
            out[label] = [_to_float(v) for v in values]
    return out


def _latest(series: list[float | None] | None) -> float | None:
    """Last non-None value from a time-series list."""
    if not series:
        return None
    for v in reversed(series):
        if v is not None:
            return v
    return None


def _series_values(table: dict, *keys: str) -> list[float | None] | None:
    """Return the first matching row series from a parsed table."""
    for k in keys:
        if k in table:
            return table[k]
    return None


def parse_financials_raw(soup: BeautifulSoup) -> dict:
    """Extract full time-series + latest-year figures from screener.in tables.

    All monetary values are in ₹ Crore. Returns a dict with:
    - Scalar fields (latest year): sales_cr, operating_profit_cr, etc.
    - Series fields (all years): sales_series, net_profit_series, cfo_series, cfi_series
      Each series is a list [oldest, ..., latest] aligned to period_labels.
    - period_labels: list of period strings e.g. ["Mar 2020", ..., "Mar 2025"]
    """
    pl = _parse_financial_table(soup, "#profit-loss")
    bs = _parse_financial_table(soup, "#balance-sheet")
    cf = _parse_financial_table(soup, "#cash-flow")

    sales_s    = _series_values(pl, "Sales")
    profit_s   = _series_values(pl, "Net Profit", "Profit after tax")
    cfo_s      = _series_values(cf, "Cash from Operating Activity")
    cfi_s      = _series_values(cf, "Cash from Investing Activity")

    return {
        # Latest-year scalars
        "sales_cr":            _latest(sales_s),
        "operating_profit_cr": _latest(_series_values(pl, "Operating Profit")),
        "net_profit_cr":       _latest(profit_s),
        "interest_cr":         _latest(_series_values(pl, "Interest")),
        "depreciation_cr":     _latest(_series_values(pl, "Depreciation")),
        "eps_ttm":             _latest(_series_values(pl, "EPS in Rs")),
        "borrowings_cr":       _latest(_series_values(bs, "Borrowings")),
        "equity_capital_cr":   _latest(_series_values(bs, "Equity Capital")),
        "reserves_cr":         _latest(_series_values(bs, "Reserves")),
        "investments_cr":      _latest(_series_values(bs, "Investments")),
        # Cash & equivalents — screener uses several row labels depending on company type
        "cash_cr": _latest(
            _series_values(bs, "Cash & Bank", "Cash & Balances with RBI", "Cash and Cash Equivalents",
                           "Cash & Equivalents", "Cash & Short Term Investments")
        ),
        "cfo_cr":              _latest(cfo_s),
        "cfi_cr":              _latest(_series_values(cf, "Cash from Investing Activity")),
        "cff_cr":              _latest(_series_values(cf, "Cash from Financing Activity")),
        # Multi-year series — used by DCF fallback and CAGR computation
        "period_labels":  pl.get("") or cf.get("") or [],
        "sales_series":   sales_s or [],
        "profit_series":  profit_s or [],
        "cfo_series":        cfo_s or [],
        "cfi_series":        cfi_s or [],
        "borrowings_series": _series_values(bs, "Borrowings") or [],
        "op_profit_series":  _series_values(pl, "Operating Profit") or [],
        "opm_series":        _series_values(pl, "OPM %") or [],
    }


def build_yfinance_info_from_screener(
    raw: dict, company_name: str | None, fin: dict | None = None
) -> dict:
    """Convert screener.in parsed ratios into a dict shaped like yfinance info.

    `raw` is the top-ratios dict (from parse_top_ratios_extended).
    `fin` is the optional financials dict (from parse_financials_raw) — when
    provided it fills totalDebt, ebitda, freeCashflow etc. that yfinance
    normally supplies but is rate-limited from giving on Render's shared IPs.

    All monetary values yfinance returns are in the stock's native currency
    (INR for .NS) in plain rupees (not crore). screener.in stores them in
    Crore, so we multiply by 1e7.
    """
    CR = 1e7  # crore → rupees

    price = raw.get("current_price")
    market_cap_cr = raw.get("market_cap_cr")
    market_cap = market_cap_cr * CR if market_cap_cr else None
    shares = (market_cap / price) if (market_cap and price and price > 0) else None

    roe_pct = raw.get("roe_pct")
    div_yield_pct = raw.get("dividend_yield_pct")

    # Pull from financial statements when available
    fin = fin or {}
    borrowings_cr  = fin.get("borrowings_cr")
    op_profit_cr   = fin.get("operating_profit_cr")
    interest_cr    = fin.get("interest_cr")
    depreciation_cr = fin.get("depreciation_cr")
    net_profit_cr  = fin.get("net_profit_cr")
    cfo_cr         = fin.get("cfo_cr")
    cfi_cr         = fin.get("cfi_cr")
    equity_cap_cr  = fin.get("equity_capital_cr")
    reserves_cr    = fin.get("reserves_cr")

    # EBITDA = Operating Profit + Depreciation (screener's OPM already nets interest)
    ebitda = None
    if op_profit_cr is not None and depreciation_cr is not None:
        ebitda = (op_profit_cr + depreciation_cr) * CR

    # Total debt = borrowings (screener's "Borrowings" row is total debt)
    total_debt = borrowings_cr * CR if borrowings_cr is not None else None

    # Free cash flow = CFO + CFI (investing is negative, so this is FCF)
    free_cashflow = None
    if cfo_cr is not None and cfi_cr is not None:
        free_cashflow = (cfo_cr + cfi_cr) * CR

    # Book equity = equity capital + reserves
    book_equity_cr = None
    if equity_cap_cr is not None and reserves_cr is not None:
        book_equity_cr = equity_cap_cr + reserves_cr

    # Debt-to-equity ratio
    debt_to_equity = None
    if borrowings_cr is not None and book_equity_cr and book_equity_cr > 0:
        debt_to_equity = (borrowings_cr / book_equity_cr) * 100  # yfinance gives this as %, e.g. 45.3

    # EPS: prefer financials table (annual EPS in Rs), fall back to top-ratios
    eps = fin.get("eps_ttm") or raw.get("eps_ttm")

    # Operating margin = Operating Profit / Sales (yfinance-style fraction, e.g. 0.15)
    sales_cr = fin.get("sales_cr")
    operating_margins = None
    if op_profit_cr is not None and sales_cr and sales_cr > 0:
        operating_margins = op_profit_cr / sales_cr

    # Revenue / earnings growth — latest full-year YoY from screener series.
    def _yoy(series: list | None) -> float | None:
        s = [v for v in (series or []) if v is not None]
        if len(s) >= 2 and s[-2] and s[-2] != 0:
            return (s[-1] - s[-2]) / abs(s[-2])
        return None

    revenue_growth = _yoy(fin.get("sales_series"))
    earnings_growth = _yoy(fin.get("profit_series"))

    return {
        "longName": company_name,
        "shortName": company_name,
        "currency": "INR",
        "financialCurrency": "INR",
        "currentPrice": price,
        "regularMarketPrice": price,
        "marketCap": round(market_cap) if market_cap else None,
        "enterpriseValue": round(market_cap + (borrowings_cr or 0) * CR) if market_cap else None,
        "sharesOutstanding": round(shares) if shares else None,
        "trailingPE": raw.get("pe"),
        "bookValue": raw.get("book_value"),
        "priceToBook": (price / raw.get("book_value")) if (price and raw.get("book_value") and raw.get("book_value") > 0) else None,
        "trailingEps": eps,
        "returnOnEquity": roe_pct / 100 if roe_pct is not None else None,
        "fiftyTwoWeekHigh": raw.get("52w_high"),
        "fiftyTwoWeekLow": raw.get("52w_low"),
        "dividendYield": div_yield_pct / 100 if div_yield_pct is not None else None,
        "country": "India",
        # Now populated from financial statements
        "totalDebt": total_debt,
        "ebitda": ebitda,
        "freeCashflow": free_cashflow,
        "debtToEquity": debt_to_equity,
        # Computed from screener financial statements
        "earningsGrowth": earnings_growth,
        "revenueGrowth": revenue_growth,
        "operatingMargins": operating_margins,
        # Cash from balance sheet (several row-label variants across company types)
        "totalCash": fin.get("cash_cr") * CR if fin and fin.get("cash_cr") is not None else None,
        "sector": raw.get("sector"),
        "industry": raw.get("industry"),
        "longBusinessSummary": None,
        "website": None,
        "fullTimeEmployees": None,
        "city": None,
    }


def _period_label_to_date(label: str | None) -> date | None:
    """'Mar 2026' -> date(2026, 3, 1). Returns None if unparseable."""
    if not label:
        return None
    try:
        return datetime.strptime(label.strip(), "%b %Y").date()
    except ValueError:
        return None


def _parse_page(html: str) -> ScreenerResult:
    soup = BeautifulSoup(html, "lxml")
    shareholding, latest_period = parse_shareholding_table(soup)
    ratios = parse_top_ratios(soup)
    fundamentals_raw = parse_top_ratios_extended(soup)
    financials_raw = parse_financials_raw(soup)
    company_name = parse_company_name(soup)
    sector, industry = parse_sector_industry(soup)
    if sector:
        fundamentals_raw["sector"] = sector
    if industry:
        fundamentals_raw["industry"] = industry

    # Promoter pledge — one of the strongest distress/governance signals in
    # Indian markets. screener.in exposes it as a "Pledged percentage" row in
    # the shareholding table (only present when promoters have pledged shares).
    for _label, _val in shareholding.items():
        if "pledge" in _label.lower():
            fundamentals_raw["pledged_pct"] = _val
            break

    as_of = _period_label_to_date(latest_period) or date.today()

    def sh(key: str) -> Datum:
        # screener.in reports shareholding as a percent (e.g. 14.38); Unit.RATIO
        # is a 0-1 fraction everywhere else in the contract (e.g. return_on_equity
        # = 0.30 for 30%), so divide by 100 to stay consistent.
        val = shareholding.get(key)
        return third_party_datum(val / 100 if val is not None else None, key, Unit.RATIO, as_of)

    def ratio(key: str) -> Datum:
        val = ratios.get(key)
        return third_party_datum(val / 100 if val is not None else None, key, Unit.RATIO, date.today())

    return ScreenerResult(
        promoter_holding_pct=sh("Promoters"),
        fii_holding_pct=sh("FIIs"),
        dii_holding_pct=sh("DIIs"),
        public_holding_pct=sh("Public"),
        roce_pct=ratio("ROCE"),
        roe_pct=ratio("ROE"),
        shareholding_as_of=as_of,
        fetch_failed=False,
        fundamentals_raw=fundamentals_raw,
        company_name=company_name,
        financials_raw=financials_raw,
    )


def _respect_rate_limit() -> None:
    global _last_request_at
    elapsed = time.monotonic() - _last_request_at
    if elapsed < MIN_REQUEST_GAP_SECONDS:
        time.sleep(MIN_REQUEST_GAP_SECONDS - elapsed)
    _last_request_at = time.monotonic()


# NSE symbols that don't match their screener.in slug (usually after a rename
# or demerger). screener's search API can't always resolve the old symbol, so
# these are pinned explicitly. Extend as new mismatches surface.
_SLUG_OVERRIDES = {
    "TATAMOTORS": "TMCV",  # Tata Motors Ltd — commercial-vehicle entity post-demerger
}


def _search_screener_slug(query: str) -> str | None:
    """Resolve a company to its screener.in slug via the search API.
    Returns e.g. 'TMCV' from '/company/TMCV/consolidated/', or None."""
    try:
        _respect_rate_limit()
        r = requests.get(
            "https://www.screener.in/api/company/search/",
            params={"q": query}, headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        r.raise_for_status()
        results = r.json()
        if results:
            parts = [p for p in (results[0].get("url") or "").split("/") if p]
            if len(parts) >= 2 and parts[0] == "company":
                return parts[1]
    except Exception:  # noqa: BLE001 — search is best-effort
        pass
    return None


def _has_financials(html: str) -> bool:
    """True if the page's profit-loss section actually has data rows. Some
    companies (standalone-only entities like IRFC) serve a valid /consolidated/
    page with EMPTY statements — we must fall back to the standalone page for
    those, not treat the empty consolidated page as authoritative."""
    try:
        soup = BeautifulSoup(html, "lxml")
        pl = _parse_financial_table(soup, "#profit-loss")
        # Real data means at least one labeled row (Sales/Revenue/…) parsed —
        # not just an empty table shell of header <tr>s (which the consolidated
        # page of a standalone-only company still renders).
        return any(k for k in pl.keys() if k != "")
    except Exception:
        return False


def _fetch_by_slug(slug: str) -> "requests.Response":
    _respect_rate_limit()
    consolidated = requests.get(
        f"{BASE_URL}/{slug}/consolidated/", headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT_SECONDS
    )
    # Prefer consolidated, but only if it actually carries financial statements.
    # A 200 with empty statements (standalone-only company) must fall through to
    # the standalone page rather than be accepted as-is.
    if consolidated.status_code == 200 and _has_financials(consolidated.text):
        return consolidated

    _respect_rate_limit()
    standalone = requests.get(
        f"{BASE_URL}/{slug}/", headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT_SECONDS
    )
    if standalone.status_code == 200:
        return standalone
    # Standalone missing too — return the consolidated response (even if empty)
    # so the caller's normal 404/empty handling applies.
    return consolidated


def _fetch_html(ticker: str) -> str:
    bare = ticker.split(".")[0]
    slug = _SLUG_OVERRIDES.get(bare.upper(), bare)
    resp = _fetch_by_slug(slug)
    # Symbol didn't match a screener slug — resolve via search (handles renames
    # and demergers, e.g. TATAMOTORS → TMCV) and retry once.
    if resp.status_code == 404 and slug == bare:
        resolved = _search_screener_slug(bare)
        if resolved and resolved.upper() != bare.upper():
            resp = _fetch_by_slug(resolved)
    resp.raise_for_status()
    return resp.text


def _cache_get(ticker: str) -> dict | None | object:
    """Returns the cached payload dict, or _NO_CACHE sentinel if there's
    nothing usable (missing, or expired for its kind). A cached failure
    (payload=None) expires much sooner than a cached success."""
    session = get_session()
    try:
        row = session.get(ScreenerCache, ticker)
        if row is None:
            return _NO_CACHE
        age = datetime.now(timezone.utc) - row.fetched_at.replace(tzinfo=timezone.utc)
        ttl = timedelta(minutes=FAILURE_CACHE_TTL_MINUTES) if row.payload is None else timedelta(hours=CACHE_TTL_HOURS)
        if age > ttl:
            return _NO_CACHE
        # Stale schema (payload predates a field addition) — force a re-fetch so
        # newer fields (financials_raw, sector, …) populate without waiting 6h.
        if isinstance(row.payload, dict) and row.payload.get("_schema") != _SCHEMA_VERSION:
            return _NO_CACHE
        return row.payload
    finally:
        session.close()


def _cache_set(ticker: str, payload: dict | None) -> None:
    session = get_session()
    try:
        row = session.get(ScreenerCache, ticker)
        if row is None:
            row = ScreenerCache(ticker=ticker, fetched_at=datetime.now(timezone.utc), payload=payload)
            session.add(row)
        else:
            row.fetched_at = datetime.now(timezone.utc)
            row.payload = payload
        session.commit()
    finally:
        session.close()


def _result_from_cached_dict(d: dict) -> ScreenerResult:
    def datum_from(key: str) -> Datum:
        c = d[key]
        return third_party_datum(c["value"], c["label"], Unit(c["unit"]), date.fromisoformat(c["provenance"]["as_of"]))

    return ScreenerResult(
        datum_from("promoter_holding_pct"), datum_from("fii_holding_pct"), datum_from("dii_holding_pct"),
        datum_from("public_holding_pct"), datum_from("roce_pct"), datum_from("roe_pct"),
        shareholding_as_of=None, fetch_failed=False,
        fundamentals_raw=d.get("fundamentals_raw"),
        company_name=d.get("company_name"),
        financials_raw=d.get("financials_raw"),
    )


def scrape_screener(ticker: str, use_cache: bool = True) -> ScreenerResult:
    """Best-effort fetch. NEVER raises — any failure (network, HTTP, parse,
    layout change) returns a result with everything missing and a reason, so
    the caller treats it exactly like any other missing data (§4.9)."""
    if use_cache:
        cached = _cache_get(ticker)
        if cached is _NO_CACHE:
            pass
        elif cached is None:
            return _failed_result("screener.in fetch failed recently (cached failure, retrying soon)")
        else:
            return _result_from_cached_dict(cached)

    try:
        html = _fetch_html(ticker)
        result = _parse_page(html)
    except requests.RequestException as exc:
        _cache_set(ticker, None)
        return _failed_result(f"screener.in request failed: {exc}")
    except Exception as exc:  # noqa: BLE001 — any parse/layout-change failure degrades, never crashes the valuation
        _cache_set(ticker, None)
        return _failed_result(f"screener.in parse failed: {exc}")

    _cache_set(ticker, result.to_dict())
    return result


def get_shareholding_pattern(ticker: str) -> dict:
    """Fetch full shareholding history from Screener.in for the Shareholding tab.

    Returns:
        {
          "latest_period": "Mar 2026",
          "current": {"Promoters": 14.38, "FIIs": 28.45, "DIIs": 43.19, "Public": 13.54, "Others": 0.23},
          "history": {"Promoters": [{"period": "Jun 2023", "value": 14.94}, ...], ...},
          "fetch_failed": false,
          "fetch_failed_reason": null
        }
    """
    try:
        html = _fetch_html(ticker)
    except requests.RequestException as exc:
        return {"fetch_failed": True, "fetch_failed_reason": f"Network error: {exc}", "current": {}, "history": {}}
    except Exception as exc:
        return {"fetch_failed": True, "fetch_failed_reason": str(exc), "current": {}, "history": {}}

    try:
        soup = BeautifulSoup(html, "lxml")
        history = parse_shareholding_history(soup)
        latest_map, latest_period = parse_shareholding_table(soup)

        # Build current breakdown for the main four categories we care about
        MAIN_CATEGORIES = ["Promoters", "FIIs", "DIIs", "Public"]
        current = {}
        for cat in MAIN_CATEGORIES:
            val = latest_map.get(cat)
            if val is not None:
                current[cat] = round(val, 2)

        # Include Others if meaningful (> 0.1%)
        others = latest_map.get("Others")
        if others and others > 0.1:
            current["Others"] = round(others, 2)

        # Compute QoQ change for latest quarter vs previous for each category
        changes = {}
        for cat, series in history.items():
            if len(series) >= 2:
                changes[cat] = round(series[-1]["value"] - series[-2]["value"], 2)

        return {
            "fetch_failed": False,
            "fetch_failed_reason": None,
            "latest_period": latest_period,
            "current": current,
            "history": {k: v for k, v in history.items() if k in MAIN_CATEGORIES + ["Others"]},
            "qoq_change": changes,
        }
    except Exception as exc:
        return {"fetch_failed": True, "fetch_failed_reason": f"Parse error: {exc}", "current": {}, "history": {}}


def get_screener_info(ticker: str) -> dict:
    """Return a yfinance-info-shaped dict from screener.in for `ticker`.

    Uses the same cache as scrape_screener() (6h TTL) so calling both in the
    same request costs only one HTTP round-trip. Returns {} on any failure —
    never raises.
    """
    try:
        result = scrape_screener(ticker)
        # Old DB cache entries may lack fundamentals_raw or financials_raw —
        # force a live re-fetch so both fields are populated.
        if not result.fetch_failed and (result.fundamentals_raw is None or result.financials_raw is None):
            result = scrape_screener(ticker, use_cache=False)
        if result.fetch_failed or not result.fundamentals_raw:
            return {}
        return build_yfinance_info_from_screener(
            result.fundamentals_raw, result.company_name, result.financials_raw
        )
    except Exception:
        return {}


def parse_quarterly_earnings(soup: BeautifulSoup) -> list[dict]:
    """Parse screener.in's #quarters table into a list of quarterly results.

    Returns [{period, sales_cr, net_profit_cr, eps}, ...] oldest→latest.
    Empty list on any parse failure. Used as the earnings-tab fallback when
    yfinance earnings_dates is unavailable (rate-limited on Render). Note
    screener has no analyst estimates, so there is no surprise/beat data —
    the frontend shows reported EPS + YoY growth instead.
    """
    q = _parse_financial_table(soup, "#quarters")
    periods = q.get("") or []
    if not periods:
        return []
    sales = q.get("Sales") or []
    profit = q.get("Net Profit") or q.get("Profit after tax") or []
    eps = q.get("EPS in Rs") or []
    out = []
    for i, period in enumerate(periods):
        out.append({
            "period": period,
            "sales_cr": sales[i] if i < len(sales) else None,
            "net_profit_cr": profit[i] if i < len(profit) else None,
            "eps": eps[i] if i < len(eps) else None,
        })
    return out


def get_quarterly_earnings(ticker: str) -> list[dict]:
    """Fetch quarterly earnings from screener.in for the earnings-tab fallback.
    Returns [] on any failure — never raises."""
    try:
        html = _fetch_html(ticker)
        soup = BeautifulSoup(html, "lxml")
        return parse_quarterly_earnings(soup)
    except Exception:
        return []


def patch_info_from_screener(ticker: str, info: dict) -> dict:
    """Fill missing fields in a yfinance-style `info` dict from screener.in.

    Only fills keys that are absent/falsy in `info` — never overwrites live
    yfinance data. Mutates and returns `info`. No-op for non-Indian tickers or
    when screener has nothing. This is the single resilience path shared by
    /analyze, /peers and /macro so yfinance rate-limiting degrades gracefully.
    """
    if not ticker.upper().endswith((".NS", ".BO")):
        return info
    try:
        screener_info = get_screener_info(ticker)
        for k, v in screener_info.items():
            if v is not None and not info.get(k):
                info[k] = v
    except Exception:
        pass
    return info


def merge_screener_data(ds, result: ScreenerResult):
    """Attach screener.in figures to a CompanyDataset. Cross-checks
    screener's ROE against yfinance's via the canonical reconciliation
    function: if they tie out, BOTH figures are promoted to
    independently_verifiable (an independent source confirms each other);
    if they diverge, both stay company_claim_only, the break is appended to
    ds.reconciliations, and confidence drops (§4.7, §4.8). A failed scrape
    leaves the dataset exactly as it was — never fabricates, never overrides."""
    if result.fetch_failed:
        return dataclasses.replace(ds, screener_unavailable_reason=result.fetch_failed_reason)

    reconciliations = list(ds.reconciliations)
    confidence = ds.confidence
    roce = result.roce_pct
    roe = result.roe_pct
    yf_roe = ds.return_on_equity

    if not roe.is_missing and not yf_roe.is_missing:
        check = reconcile("screener ROE vs yfinance ROE", roe.value, yf_roe.value, tolerance_pct=15.0)
        reconciliations.append(check)
        if check.passed:
            roe = promote_to_verified(roe)
            yf_roe = promote_to_verified(yf_roe)
        else:
            confidence = max(0.0, confidence - 10.0)

    return dataclasses.replace(
        ds,
        return_on_equity=yf_roe,
        reconciliations=reconciliations,
        confidence=confidence,
        screener_roce=roce,
        screener_promoter_pct=result.promoter_holding_pct,
        screener_fii_pct=result.fii_holding_pct,
        screener_dii_pct=result.dii_holding_pct,
        screener_public_pct=result.public_holding_pct,
    )
