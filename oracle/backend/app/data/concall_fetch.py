"""Fetch concall / investor presentation transcripts from NSE announcements.

NSE's announcements API returns a list of corporate filings with attachment
links. We filter for concall/transcript/investor-presentation documents,
download the PDF, and extract the first N characters of text.

Never raises — returns empty on any error so it can't break analysis.
"""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime

logger = logging.getLogger(__name__)

_CONCALL_KEYWORDS = {
    "conference call", "concall", "con call", "investor presentation",
    "earnings call", "analyst meet", "investor meet", "transcript",
    "q1 results", "q2 results", "q3 results", "q4 results",
    "quarterly results", "annual results",
}
_MAX_TEXT_CHARS = 8000  # ~2000 tokens — enough for key management commentary


def _is_concall(subject: str) -> bool:
    low = subject.lower()
    return any(kw in low for kw in _CONCALL_KEYWORDS)


def _fetch_nse_announcements(symbol: str) -> list[dict]:
    """Return list of recent NSE announcements for the symbol."""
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


def _extract_pdf_text(url: str) -> str:
    """Download PDF from url and extract text. Returns empty string on failure."""
    try:
        import io
        from curl_cffi.requests import Session as CurlSession
        session = CurlSession(impersonate="chrome")
        resp = session.get(url, timeout=20)
        if resp.status_code != 200:
            return ""

        # Try PyMuPDF first (faster)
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

        # Fallback: pdfminer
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
        logger.debug("PDF extraction failed: %s", e)
    return ""


def get_concall_documents(ticker: str, max_docs: int = 3) -> list[dict]:
    """Return up to max_docs recent concall documents for ticker with extracted text.

    Each item: {quarter, date, subject, pdf_url, text_excerpt, char_count}
    """
    symbol = ticker.split(".")[0].upper()
    announcements = _fetch_nse_announcements(symbol)
    docs = []

    logger.info("concall_fetch: %d announcements for %s", len(announcements), symbol)
    for ann in announcements:
        subject = (ann.get("subject") or ann.get("desc") or "").strip()
        if not _is_concall(subject):
            continue
        logger.info("concall_fetch: matched subject=%r", subject)

        # Get attachment URL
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
            quarter = _infer_quarter(parsed_date)
            date_iso = parsed_date.strftime("%Y-%m-%d")
        except Exception:
            try:
                parsed_date = datetime.strptime(ann_date[:10], "%d-%b-%Y")
                quarter = _infer_quarter(parsed_date)
                date_iso = parsed_date.strftime("%Y-%m-%d")
            except Exception:
                quarter = "Unknown"
                date_iso = ann_date

        text = ""
        if pdf_url:
            text = _extract_pdf_text(pdf_url)

        docs.append({
            "quarter": quarter,
            "date": date_iso,
            "subject": subject,
            "pdf_url": pdf_url,
            "text_excerpt": text,
            "char_count": len(text),
        })

        if len(docs) >= max_docs:
            break

    return docs


def _infer_quarter(dt: datetime) -> str:
    """Infer NSE financial quarter from date (Apr–Jun = Q1, Jul–Sep = Q2, etc.)."""
    m = dt.month
    y = dt.year
    if m in (4, 5, 6):
        return f"Q1 FY{str(y+1)[-2:]}"
    elif m in (7, 8, 9):
        return f"Q2 FY{str(y+1)[-2:]}"
    elif m in (10, 11, 12):
        return f"Q3 FY{str(y+1)[-2:]}"
    else:
        return f"Q4 FY{str(y)[-2:]}"
