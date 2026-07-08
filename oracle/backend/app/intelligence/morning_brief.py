"""'What changed overnight' morning brief (ORVE Engine premium feature #6).

Every morning, one screen: the handful of things that actually changed in the
user's world since yesterday — a stock crossing into its buy range, a thesis
weakening, delivery spiking, a review coming due. Built off signals that already
exist (score snapshots/alerts, delivery data, journal); this module just
gathers, de-duplicates, ranks by materiality, and narrates.

Descriptive only (SEBI-safe): it reports what changed, never "buy/sell".
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict


# Change types, their display tone, and how material they are (higher = surfaced
# first, and the per-ticker winner when several changes hit the same stock).
_MATERIALITY = {
    "buy_range": 100,          # price crossed into the accumulation range
    "thesis_weakened": 90,     # verdict downgrade / big score drop
    "thesis_strengthened": 70, # verdict upgrade
    "distribution": 65,        # delivery says real selling
    "accumulation": 60,        # delivery says real buying
    "delivery_spike": 50,
    "review_due": 30,          # a logged decision is due for its review
}
_TONE = {
    "buy_range": "green", "thesis_strengthened": "green", "accumulation": "green",
    "thesis_weakened": "red", "distribution": "red",
    "delivery_spike": "warn", "review_due": "neutral",
}


@dataclass
class BriefItem:
    type: str
    ticker: str
    company_name: str | None
    tone: str
    detail: str
    materiality: int


@dataclass
class MorningBrief:
    count: int = 0
    headline: str = ""
    items: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def assemble_brief(changes: list[dict], max_items: int = 5) -> MorningBrief:
    """`changes` = [{type, ticker, company_name?, detail}]. Pure function:
    de-dupe to the single most material change per ticker, rank, cap, narrate."""
    best_per_ticker: dict[str, BriefItem] = {}
    for ch in changes:
        typ = ch.get("type")
        if typ not in _MATERIALITY:
            continue
        ticker = ch.get("ticker")
        if not ticker:
            continue
        item = BriefItem(
            type=typ, ticker=ticker, company_name=ch.get("company_name"),
            tone=_TONE.get(typ, "neutral"), detail=ch.get("detail") or "",
            materiality=_MATERIALITY[typ],
        )
        cur = best_per_ticker.get(ticker)
        if cur is None or item.materiality > cur.materiality:
            best_per_ticker[ticker] = item

    ranked = sorted(best_per_ticker.values(), key=lambda i: i.materiality, reverse=True)[:max_items]
    brief = MorningBrief(count=len(ranked), items=[i.__dict__ for i in ranked])
    brief.headline = _headline(len(ranked))
    return brief


def _headline(n: int) -> str:
    if n == 0:
        return "Nothing material changed overnight"
    if n == 1:
        return "1 thing changed in your world"
    return f"{n} things changed in your world"


# ── DB assembler ────────────────────────────────────────────────────────────

def brief_for(user_id: str, session=None, conn=None, max_items: int = 5) -> MorningBrief:
    """Gather overnight changes for a user's tracked stocks and build the brief.

    Sources (all best-effort — a failure in one never breaks the brief):
      * OrveScoreAlert  -> verdict flips / score moves (thesis_weakened / strengthened)
      * delivery signal -> accumulation / distribution / spike on tracked tickers
      * DecisionLog     -> reviews coming due
    """
    from app.db.session import get_session
    own_session = session is None
    if own_session:
        session = get_session()

    changes: list[dict] = []
    try:
        _gather_score_alerts(session, user_id, changes)
        _gather_review_due(session, user_id, changes)
        tickers = _tracked_tickers(session, user_id)
        _gather_delivery(tickers, changes, conn)
    except Exception:
        pass
    finally:
        if own_session:
            session.close()

    return assemble_brief(changes, max_items=max_items)


def _gather_score_alerts(session, user_id, changes):
    from app.db.models import OrveScoreAlert
    try:
        alerts = (session.query(OrveScoreAlert)
                  .filter_by(seen=False)
                  .order_by(OrveScoreAlert.created_at.desc()).limit(30).all())
    except Exception:
        return
    for a in alerts:
        improved = (a.new_verdict in ("BUY",) and a.old_verdict in ("WATCH", "AVOID")) or \
                   ((a.new_score or 0) > (a.old_score or 0) and a.kind == "score_move")
        typ = "thesis_strengthened" if improved else "thesis_weakened"
        changes.append({"type": typ, "ticker": a.ticker, "company_name": a.company_name,
                        "detail": a.detail or f"{a.old_verdict or '?'} → {a.new_verdict or '?'}"})


def _gather_review_due(session, user_id, changes):
    from datetime import datetime, timezone
    from app.db.models import DecisionLog
    try:
        rows = session.query(DecisionLog).filter_by(user_id=user_id, action="BUY").all()
    except Exception:
        return
    for r in rows:
        if r.reviewed_at is not None or not r.created_at:
            continue
        created = r.created_at if r.created_at.tzinfo else r.created_at.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - created).days
        if age in (30, 90, 180) or age > 180:
            changes.append({"type": "review_due", "ticker": r.ticker, "company_name": r.company_name,
                            "detail": f"Your {r.action} thesis is {age} days old — time for a review."})


def _tracked_tickers(session, user_id) -> list[str]:
    from app.db.models import VedaUniverseStock, VedaPortfolioHolding
    tickers = set()
    try:
        for row in session.query(VedaUniverseStock.ticker).filter_by(user_id=user_id).all():
            tickers.add(row[0])
        for row in session.query(VedaPortfolioHolding.ticker).filter_by(user_id=user_id).all():
            tickers.add(row[0])
    except Exception:
        pass
    return list(tickers)


def _gather_delivery(tickers, changes, conn):
    if not tickers:
        return
    from app.data import store
    from app.intelligence.delivery import signal_for
    own = conn is None
    try:
        if own:
            conn = store.connect()
    except Exception:
        return
    try:
        for t in tickers[:40]:
            try:
                isin = store.resolve_isin(t, conn)
                if not isin:
                    continue
                sig = signal_for(isin, conn)
            except Exception:
                continue
            if sig.signal == "ACCUMULATION":
                changes.append({"type": "accumulation", "ticker": t, "detail": sig.headline})
            elif sig.signal == "DISTRIBUTION":
                changes.append({"type": "distribution", "ticker": t, "detail": sig.headline})
            elif getattr(sig, "spike", False):
                changes.append({"type": "delivery_spike", "ticker": t, "detail": sig.headline})
    finally:
        if own:
            try:
                conn.close()
            except Exception:
                pass
