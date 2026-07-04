"""Concall transcript summarization and quarter-over-quarter delta detection.

Uses the same Groq LLM that powers the narrative system. Extracts:
- 3-5 bullet point summary of management commentary
- Themes that appeared vs disappeared vs intensified vs retreated vs the prior quarter
- Key phrases / guidance items

Stored in ConcallSummary table. Never raises — degrades to empty on any error.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are an institutional equity analyst specialising in reading Indian management commentary.
You receive a concall transcript excerpt and (optionally) the prior quarter's summary.
Your job is precise signal extraction — not sentiment, not platitudes. Find what management actually said and what changed.

Output ONLY valid JSON in this exact schema (no markdown, no commentary outside JSON):
{
  "summary_bullets": ["<string>", ...],   // 3-5 punchy bullets on what management said. Each < 20 words.
  "guidance": "<string | null>",          // Revenue/margin/capex guidance if explicitly stated, else null.
  "new_themes": ["<string>", ...],        // Topics introduced this quarter not in prior (list of strings, can be empty)
  "dropped_themes": ["<string>", ...],    // Topics prominent in prior quarter now absent (can be empty, empty if no prior)
  "intensified": ["<string>", ...],       // Topics mentioned more confidently/frequently than prior
  "retreated": ["<string>", ...],         // Topics management hedged or softened vs prior
  "red_flags": ["<string>", ...]          // Anything that sounds like excuse-making, blame-shifting, or vague non-answers
}

Rules:
- Keep each string < 12 words.
- If no prior quarter provided, leave new_themes/dropped_themes/intensified/retreated empty.
- Do not invent numbers — only quote from the transcript.
- red_flags should be rare; only flag clear evasions.
"""


def _call_llm(user_prompt: str) -> dict:
    from app.narrative.generate import _call_llm as _raw_llm
    raw = _raw_llm(_SYSTEM_PROMPT, user_prompt)
    # Strip any accidental markdown fences
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


def summarise_concall(
    ticker: str,
    company_name: str,
    quarter: str,
    text: str,
    prior_summary: dict | None = None,
) -> dict:
    """Summarise a concall transcript and diff vs prior quarter.

    Returns the parsed JSON dict from the LLM, or an error dict on failure.
    """
    if not text or len(text) < 200:
        return {"error": "transcript too short to summarise"}

    prior_section = ""
    if prior_summary and prior_summary.get("summary_bullets"):
        bullets = "\n".join(f"- {b}" for b in prior_summary["summary_bullets"])
        themes = ", ".join((prior_summary.get("new_themes") or []) + (prior_summary.get("intensified") or []))
        prior_section = f"\n\nPRIOR QUARTER SUMMARY ({prior_summary.get('quarter', 'previous')}):\n{bullets}"
        if themes:
            prior_section += f"\nKey themes then: {themes}"

    prompt = (
        f"Company: {company_name} ({ticker})\n"
        f"Quarter: {quarter}\n"
        f"\nTRANSCRIPT EXCERPT:\n{text[:7500]}"
        f"{prior_section}"
        f"\n\nSummarise and extract delta vs prior quarter."
    )

    try:
        result = _call_llm(prompt)
        result["quarter"] = quarter
        result["ticker"] = ticker
        return result
    except Exception as e:
        logger.warning("concall summarise failed for %s %s: %s", ticker, quarter, e)
        return {"error": str(e), "quarter": quarter, "ticker": ticker}


def fetch_and_store_concall(ticker: str, company_name: str, session) -> list[dict]:
    """Fetch latest concall docs, summarise, store in DB. Returns stored summaries."""
    from app.data.concall_fetch import get_concall_documents
    from app.db.models import ConcallSummary

    result = get_concall_documents(ticker, max_docs=2)
    docs = result.get("docs", [])
    fetch_status = result.get("status", "ok")
    if not docs:
        return [], fetch_status

    stored = []
    prior_summary = None

    for doc in reversed(docs):  # oldest first so prior is available for next
        quarter = doc["quarter"]

        # Skip if already stored for this quarter
        existing = (
            session.query(ConcallSummary)
            .filter_by(ticker=ticker, quarter=quarter)
            .first()
        )
        if existing:
            prior_summary = existing.summary_json
            stored.append(_row_to_dict(existing))
            continue

        text = doc.get("text_excerpt") or ""
        summary = None

        if text and len(text) >= 200:
            summary = summarise_concall(
                ticker=ticker,
                company_name=company_name,
                quarter=quarter,
                text=text,
                prior_summary=prior_summary,
            )
            if "error" in summary:
                logger.warning("concall summary error for %s %s: %s", ticker, quarter, summary["error"])
                summary = None

        # Always store the filing metadata even when PDF text is unavailable
        row = ConcallSummary(
            ticker=ticker,
            company_name=company_name,
            quarter=quarter,
            doc_date=doc.get("date"),
            doc_subject=doc.get("subject"),
            pdf_url=doc.get("pdf_url"),
            text_excerpt=text[:3000],
            summary_json=summary,
            fetched_at=datetime.now(timezone.utc),
        )
        session.add(row)
        session.commit()
        if summary:
            prior_summary = summary
        stored.append(_row_to_dict(row))

    return stored, fetch_status


def _row_to_dict(row) -> dict:
    return {
        "id": row.id,
        "ticker": row.ticker,
        "quarter": row.quarter,
        "doc_date": row.doc_date,
        "doc_subject": row.doc_subject,
        "pdf_url": row.pdf_url,
        "summary": row.summary_json,
        "fetched_at": row.fetched_at.isoformat() if row.fetched_at else None,
    }
