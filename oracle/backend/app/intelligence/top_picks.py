"""Top Picks engine (ORVE Engine — the discovery face).

Turns a universe of stocks into ranked "pick cards": for each survivor of the
quality gate, the model's verdict, the accumulation range the math supports, a
horizon, and 2-4 concrete flip-triggers that would change the call. This is pure
orchestration over parts that already exist (quality gate, ORVE Score, blend,
scenario falsifiers, delivery/FD signals) — see ORVE_ENGINE_SPEC.md.

Everything here is descriptive/conditional (SEBI-safe): "the math supports
accumulating below ₹X" and "this is what would change the call", never a
directive to buy.
"""

from __future__ import annotations

# Margin of safety we want before the math "supports accumulating": the
# accumulation ceiling sits this far below blended fair value.
_DESIRED_MOS = 0.15
_DEFAULT_HORIZON_YEARS = 3


def _pillar_label(key: str) -> str:
    return {"value": "valuation", "quality": "quality", "moat": "moat",
            "safety": "balance-sheet safety", "growth": "growth"}.get(key, key)


def _why(analysis: dict, intel: dict, upside: float | None) -> str:
    pillars = intel.get("pillars") or {}
    # highest-scoring pillar as the headline strength
    best = None
    if isinstance(pillars, dict) and pillars:
        try:
            best = max(pillars.items(), key=lambda kv: (kv[1] or 0) if isinstance(kv[1], (int, float)) else -1)
        except ValueError:
            best = None
    parts = []
    if best and isinstance(best[1], (int, float)):
        parts.append(f"strong {_pillar_label(best[0])} ({best[1]:.0f})")
    if upside is not None:
        if upside > 0:
            parts.append(f"~{upside:.0f}% below the blend's fair value")
        else:
            parts.append(f"~{abs(upside):.0f}% above fair value")
    green = intel.get("green_flags") or []
    if not parts and green:
        parts.append(str(green[0]))
    return ("; ".join(parts) or "meets the quality bar").capitalize() + "."


def _flip_triggers(analysis: dict, intel: dict, accumulation_below: float | None,
                   currency: str) -> list[str]:
    triggers: list[str] = []
    # 1) price-based, checkable daily from the pipeline
    if accumulation_below:
        triggers.append(
            f"Price crossing {currency}{accumulation_below:,.0f} — the level where the "
            f"margin of safety opens up (checked daily).")
    # 2) fundamental / scenario falsifiers (what would prove the case wrong)
    sv = analysis.get("scenario_view") or {}
    base = sv.get("base") or {}
    for f in (base.get("falsifiers") or [])[:2]:
        triggers.append(str(f))
    # 3) existing red flags become monitoring conditions
    for rf in (intel.get("red_flags") or [])[:1]:
        triggers.append(f"Watch: {rf}")
    return triggers[:4]


def build_pick_card(analysis: dict, desired_mos: float = _DESIRED_MOS,
                    currency: str = "₹") -> dict | None:
    """Build one pick card from a full /analyze payload. Returns None if the
    analysis lacks a usable score (can't rank it)."""
    intel = analysis.get("intelligence") or {}
    score = intel.get("orve_score")
    if score is None:
        return None

    blended = analysis.get("blended") or {}
    price = analysis.get("current_price")
    fair_value = blended.get("base")
    upside = blended.get("upside_pct_base")

    accumulation_below = round(fair_value * (1 - desired_mos), 2) if fair_value else None
    in_range = (price is not None and accumulation_below is not None and price <= accumulation_below)

    delivery = analysis.get("delivery_signal") or {}
    fd = analysis.get("fd_benchmark") or {}

    return {
        "ticker": analysis.get("ticker"),
        "company_name": analysis.get("company_name"),
        "sector": (analysis.get("fundamentals") or {}).get("sector"),
        "verdict": intel.get("verdict"),
        "orve_score": round(score, 1) if isinstance(score, (int, float)) else score,
        "current_price": price,
        "fair_value": fair_value,
        "upside_pct": round(upside, 1) if isinstance(upside, (int, float)) else None,
        "accumulation_below": accumulation_below,
        "in_accumulation_range": in_range,
        "horizon_years": _DEFAULT_HORIZON_YEARS,
        "why": _why(analysis, intel, upside),
        "flip_triggers": _flip_triggers(analysis, intel, accumulation_below, currency),
        "delivery_tone": delivery.get("tone"),
        "delivery_signal": delivery.get("signal"),
        "beats_fd": fd.get("beats_fd"),
    }


def rank_picks(cards: list[dict], top_n: int = 20) -> list[dict]:
    """Rank valid pick cards by ORVE Score (desc) and tag ranks. Cards without a
    numeric score are dropped."""
    scored = [c for c in cards if isinstance(c.get("orve_score"), (int, float))]
    scored.sort(key=lambda c: c["orve_score"], reverse=True)
    top = scored[:top_n]
    for i, c in enumerate(top, 1):
        c["rank"] = i
    return top


def run_batch(universe: list[str], analyze_fn, quality_fn=None, top_n: int = 20) -> dict:
    """Score a universe into ranked pick cards.

    analyze_fn(ticker) -> full /analyze dict (may raise; skipped on failure).
    quality_fn(ticker) -> the strict Sovrenn-style quality gate result
    (something with .passed and .checks), used as a trust BADGE attached to
    every card, not a hard pre-filter. Every stock in the universe still
    gets analysed and ranked by ORVE score regardless of gate result.

    This was a real bug, not a design choice: quality_fn used to SKIP a
    stock entirely (never even scoring it) if it failed the gate. That gate
    requires every one of 6 strict checks simultaneously (ROCE, D/E, growth,
    listing age, etc.) — live testing a 100-stock real-market universe
    returned ZERO passes, meaning Top Picks could structurally never
    surface a single result no matter how good the underlying ORVE scores
    were. Now the gate is informational: shown per-card, never exclusionary.
    """
    considered = 0
    gate_failed = 0
    errored = 0
    cards: list[dict] = []

    for ticker in universe:
        considered += 1
        gate_result = None
        if quality_fn is not None:
            try:
                gate_result = quality_fn(ticker)
                if gate_result is not None and not getattr(gate_result, "passed", True):
                    gate_failed += 1
            except Exception:
                gate_result = None
        try:
            analysis = analyze_fn(ticker)
            card = build_pick_card(analysis)
            if card is not None:
                if gate_result is not None:
                    card["quality_gate_passed"] = getattr(gate_result, "passed", None)
                    failing = getattr(gate_result, "failing_checks", None)
                    card["quality_gate_note"] = (
                        f"Strict screen: {len(failing)} check(s) missed" if failing else "Strict screen: passed"
                    ) if gate_result is not None else None
                cards.append(card)
        except Exception:
            errored += 1
            continue

    picks = rank_picks(cards, top_n)
    return {
        "considered": considered,
        "gate_failed": gate_failed,
        "errored": errored,
        "scored": len(cards),
        "picks": picks,
    }
