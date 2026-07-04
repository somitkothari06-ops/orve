"""Fetch concall / investor presentation transcripts from BSE filings.

BSE's filing search API is the most reliable source for Indian concall
transcripts — companies are required to file them there. We search by
company code, filter for concall/investor-presentation categories, and
extract text from the PDF attachment.

Falls back to NSE announcements if BSE lookup fails.
Never raises — returns empty on any error.
"""

from __future__ import annotations

import logging
from datetime import datetime

logger = logging.getLogger(__name__)

_CONCALL_KEYWORDS = {
    "conference call", "concall", "con call", "investor presentation",
    "earnings call", "analyst meet", "investor meet", "transcript",
    "q1", "q2", "q3", "q4", "quarterly results", "annual results",
    "post result", "post-result", "earnings call transcript",
    "earnings", "post result call", "analyst/investor meet",
}
_MAX_TEXT_CHARS = 8000


_INTIMATION_SUFFIXES = ("- intimation", "-intimation", "- prior intimation")

def _is_concall(subject: str) -> bool:
    low = subject.lower()
    # Skip pre-meeting intimations — they have no transcript attached
    if any(low.endswith(s) for s in _INTIMATION_SUFFIXES):
        return False
    return any(kw in low for kw in _CONCALL_KEYWORDS)


# ── BSE lookup ────────────────────────────────────────────────────────────

# In-process cache: {symbol -> scrip_code} populated on first call, reused for all subsequent
_BSE_CODE_CACHE: dict[str, str] = {}
_BSE_CACHE_LOADED = False

def _load_bse_code_cache() -> bool:
    """Fetch the full BSE equity list once and cache symbol→scrip_code mapping."""
    global _BSE_CACHE_LOADED
    if _BSE_CACHE_LOADED:
        return True
    try:
        from curl_cffi.requests import Session as CurlSession
        s = CurlSession(impersonate="chrome")
        # Single call — no segment filter, returns all ~5000 active equities + SME
        for url in [
            "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w?Group=&Scripcode=&industry=&segment=Equity&status=Active&scripname=",
            "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w?Group=&Scripcode=&industry=&segment=SME&status=Active&scripname=",
        ]:
            r = s.get(url, timeout=12, headers={"Referer": "https://www.bseindia.com/"})
            if r.status_code == 200:
                for item in r.json():
                    sid = (item.get("scrip_id") or "").upper()
                    code = str(item.get("SCRIP_CD") or "")
                    if sid and code:
                        _BSE_CODE_CACHE[sid] = code
        _BSE_CACHE_LOADED = bool(_BSE_CODE_CACHE)
        logger.info("BSE code cache loaded: %d symbols", len(_BSE_CODE_CACHE))
        return _BSE_CACHE_LOADED
    except Exception as e:
        logger.warning("BSE cache load failed: %s", e)
        return False


def _bse_code_for_symbol(symbol: str) -> tuple[str | None, str]:
    """Look up BSE scrip code for a bare NSE symbol.

    Returns (scrip_code, status): 'found' | 'not_found' | 'api_error'
    """
    sym_upper = symbol.upper()
    # Fast path: already in cache
    if sym_upper in _BSE_CODE_CACHE:
        return _BSE_CODE_CACHE[sym_upper], "found"
    # Load cache if not yet done
    loaded = _load_bse_code_cache()
    if not loaded:
        return None, "api_error"
    code = _BSE_CODE_CACHE.get(sym_upper)
    if code:
        return code, "found"
    return None, "not_found"


def _fetch_bse_filings(scrip_code: str) -> list[dict]:
    """Fetch recent filings for a BSE scrip code."""
    try:
        from curl_cffi.requests import Session as CurlSession
        s = CurlSession(impersonate="chrome")
        # BSE filings API — returns last 100 filings
        url = (
            f"https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
            f"?pageno=1&strCat=-1&strPrevDate=&strScrip={scrip_code}"
            f"&strSearch=P&strToDate=&strType=C&subcategory=-1"
        )
        r = s.get(url, timeout=10, headers={"Referer": "https://www.bseindia.com/"})
        if r.status_code == 200:
            data = r.json()
            return data.get("Table", []) or []
    except Exception as e:
        logger.debug("BSE filings fetch failed for %s: %s", scrip_code, e)
    return []


def _nse_announcements_url(symbol: str) -> str:
    return f"https://www.nseindia.com/get-quotes/equity?symbol={symbol}"


# ── NSE fallback ──────────────────────────────────────────────────────────

def _fetch_nse_announcements(symbol: str) -> list[dict]:
    try:
        from curl_cffi.requests import Session as CurlSession
        session = CurlSession(impersonate="chrome")
        session.get("https://www.nseindia.com", timeout=8)
        url = f"https://www.nseindia.com/api/announcements?index=equities&symbol={symbol}"
        resp = session.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            return data.get("data", []) if isinstance(data, dict) else (data or [])
    except Exception as e:
        logger.debug("NSE announcements fetch failed for %s: %s", symbol, e)
    return []


# ── PDF text extraction ───────────────────────────────────────────────────

def _extract_pdf_text(url: str) -> str:
    try:
        import io
        from curl_cffi.requests import Session as CurlSession
        session = CurlSession(impersonate="chrome")
        resp = session.get(url, timeout=25)
        if resp.status_code != 200:
            logger.debug("PDF fetch %s returned %d", url, resp.status_code)
            return ""

        try:
            import fitz  # PyMuPDF
            doc = fitz.open(stream=resp.content, filetype="pdf")
            text = ""
            for page in doc:
                text += page.get_text()
                if len(text) > _MAX_TEXT_CHARS:
                    break
            return text[:_MAX_TEXT_CHARS]
        except ImportError:
            pass

        try:
            from pdfminer.high_level import extract_text_to_fp
            from pdfminer.layout import LAParams
            buf = io.BytesIO(resp.content)
            out = io.StringIO()
            extract_text_to_fp(buf, out, laparams=LAParams(), output_type="text", codec="utf-8")
            return out.getvalue()[:_MAX_TEXT_CHARS]
        except ImportError:
            pass

    except Exception as e:
        logger.debug("PDF extraction failed for %s: %s", url, e)
    return ""


# ── Main entry point ──────────────────────────────────────────────────────

def get_concall_documents(ticker: str, max_docs: int = 3) -> dict:
    """Return up to max_docs recent concall documents with extracted text.

    Returns {docs: [...], status: 'ok'|'not_found'|'api_error'|'no_filings'}
    status lets the caller show appropriate messaging to the user.
    """
    symbol = ticker.split(".")[0].upper()
    docs = []

    # ── Try BSE first ──────────────────────────────────────────────────
    scrip_code, lookup_status = _bse_code_for_symbol(symbol)
    logger.info("concall_fetch: BSE scrip_code=%s status=%s for %s", scrip_code, lookup_status, symbol)

    if scrip_code:
        filings = _fetch_bse_filings(scrip_code)
        logger.info("concall_fetch: %d BSE filings for %s", len(filings), symbol)

        for filing in filings:
            # SUBCATNAME is cleaner ("Earnings Call Transcript") vs full NEWSSUB boilerplate
            subject = (filing.get("SUBCATNAME") or filing.get("NEWSSUB") or filing.get("sub") or "").strip()

            if not _is_concall(subject):
                continue

            logger.info("concall_fetch: BSE matched subject=%r", subject)

            news_id = filing.get("NEWSID") or filing.get("news_id") or ""
            # Link to NSE quote page — server-rendered, always works as a direct link
            pdf_url = _nse_announcements_url(symbol)
            # Store the filing description from the MORE field
            if not subject and filing.get("MORE"):
                subject = filing["MORE"][:200]

            date_str = (filing.get("NEWS_DT") or filing.get("date") or "").strip()
            try:
                parsed_date = datetime.strptime(date_str[:10], "%Y-%m-%d")
            except Exception:
                try:
                    parsed_date = datetime.strptime(date_str[:10], "%d/%m/%Y")
                except Exception:
                    parsed_date = None

            quarter = _infer_quarter(parsed_date) if parsed_date else "Unknown"
            date_iso = parsed_date.strftime("%Y-%m-%d") if parsed_date else date_str

            text = _extract_pdf_text(pdf_url) if pdf_url else ""

            docs.append({
                "quarter": quarter,
                "date": date_iso,
                "subject": subject,
                "pdf_url": pdf_url,
                "text_excerpt": text,
                "char_count": len(text),
                "source": "bse",
            })

            if len(docs) >= max_docs:
                break

    # ── Fallback: NSE announcements ────────────────────────────────────
    if not docs:
        logger.info("concall_fetch: BSE returned nothing, trying NSE for %s", symbol)
        announcements = _fetch_nse_announcements(symbol)
        logger.info("concall_fetch: %d NSE announcements for %s", len(announcements), symbol)

        for ann in announcements:
            subject = (ann.get("subject") or ann.get("desc") or "").strip()
            if not _is_concall(subject):
                continue
            logger.info("concall_fetch: NSE matched subject=%r", subject)

            attachments = ann.get("attchmntFile") or ann.get("attachment") or ""
            if isinstance(attachments, list):
                pdf_url = attachments[0] if attachments else ""
            else:
                pdf_url = str(attachments)
            if pdf_url and not pdf_url.startswith("http"):
                pdf_url = f"https://nsearchives.nseindia.com/corporate/{pdf_url}"

            ann_date = (ann.get("an_dt") or ann.get("date") or "").strip()
            try:
                parsed_date = datetime.strptime(ann_date, "%d-%b-%Y %H:%M:%S")
            except Exception:
                try:
                    parsed_date = datetime.strptime(ann_date[:10], "%d-%b-%Y")
                except Exception:
                    parsed_date = None

            quarter = _infer_quarter(parsed_date) if parsed_date else "Unknown"
            date_iso = parsed_date.strftime("%Y-%m-%d") if parsed_date else ann_date
            text = _extract_pdf_text(pdf_url) if pdf_url else ""

            docs.append({
                "quarter": quarter,
                "date": date_iso,
                "subject": subject,
                "pdf_url": pdf_url,
                "text_excerpt": text,
                "char_count": len(text),
                "source": "nse",
            })
            if len(docs) >= max_docs:
                break

    if docs:
        return {"docs": docs, "status": "ok"}
    if lookup_status == "api_error":
        return {"docs": [], "status": "api_error"}
    if lookup_status == "not_found":
        return {"docs": [], "status": "not_found"}
    return {"docs": [], "status": "no_filings"}


def _infer_quarter(dt: datetime) -> str:
    m, y = dt.month, dt.year
    if m in (4, 5, 6):   return f"Q1 FY{str(y+1)[-2:]}"
    elif m in (7, 8, 9): return f"Q2 FY{str(y+1)[-2:]}"
    elif m in (10,11,12):return f"Q3 FY{str(y+1)[-2:]}"
    else:                 return f"Q4 FY{str(y)[-2:]}"
