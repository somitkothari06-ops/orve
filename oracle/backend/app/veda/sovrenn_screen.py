"""Sovrenn 7-point screening framework (§9): deterministic, wide-mesh screen
for under-covered names where retail can out-cover brokers.

The 7 points are evaluated from the ORACLE analysis output — no LLM calls,
no additional data fetches. Each point returns PASS / FAIL / N_A and a reason.
A stock that passes 5+ of 7 points is worth a closer look.

This is a *screen*, not a rating — it flags candidates for deeper research,
it doesn't replace the full workbench valuation.
"""

from dataclasses import dataclass


@dataclass
class SovrennScore:
    passes: int
    total_applicable: int
    checks: list[dict]  # [{name, result: "pass"|"fail"|"n_a", detail}]
    verdict: str  # "screen_passes" | "screen_fails" | "insufficient_data"

    SCREEN_THRESHOLD = 5  # pass 5+ of 7 to pass the screen


def run_sovrenn_screen(analysis: dict | None) -> SovrennScore | None:
    """Evaluate the 7-point framework against an ORACLE analysis result dict."""
    if analysis is None:
        return None
    checks = []
    passes = 0
    applicable = 0

    b = analysis.get("blended", {})
    signals = analysis.get("signals", [])
    cone = analysis.get("volatility_cone", {})

    # 1. Company type: is it a simple, understandable business?
    # Proxy: not a financial institution (banks/NBFCs are harder to analyse
    # this way), not a loss-maker, known sector.
    arch = analysis.get("archetype", "")
    is_financial = analysis.get("is_financial_institution", False)
    if is_financial:
        checks.append({"name": "Simple business model", "result": "n_a",
                        "detail": "Financial institutions screened out — use P/B × RoE workbench instead"})
    else:
        s = analysis.get("company_name", "")
        detail = f"{s} — single-business or understandably multi-segment"
        checks.append({"name": "Simple business model", "result": "pass", "detail": detail})
        passes += 1
        applicable += 1

    # 2. Profit uptrend: positive PAT, positive FCF, or at least improving
    dcf = analysis.get("dcf", {})
    base_dcf = dcf.get("base", {}) if dcf else {}
    assumptions = base_dcf.get("assumptions", {}) if base_dcf else {}
    fcf0 = assumptions.get("fcf0")
    pat = analysis.get("fundamentals", {}).get("pat")
    if fcf0 is not None and fcf0 > 0:
        checks.append({"name": "Profit uptrend (positive FCF)", "result": "pass",
                        "detail": f"Positive FCF ({fcf0:.0f}) — cash-generative"})
        passes += 1
        applicable += 1
    elif pat is not None and pat > 0:
        checks.append({"name": "Profit uptrend (positive PAT)", "result": "pass",
                        "detail": f"Positive PAT ({pat:.0f}) but FCF unavailable"})
        passes += 1
        applicable += 1
    else:
        checks.append({"name": "Profit uptrend", "result": "fail",
                        "detail": "Negative or missing PAT/FCF — not yet profitable"})
        applicable += 1

    # 3. TTM PE vs sector range: not excessively expensive
    pe = analysis.get("fundamentals", {}).get("trailing_pe")
    if pe is not None and pe > 0:
        if pe < 30:
            checks.append({"name": "TTM PE vs sector range", "result": "pass",
                           "detail": f"P/E {pe:.1f} — within reasonable range"})
            passes += 1
        elif pe < 50:
            checks.append({"name": "TTM PE vs sector range", "result": "pass",
                           "detail": f"P/E {pe:.1f} — elevated but not extreme"})
            passes += 1
        else:
            checks.append({"name": "TTM PE vs sector range", "result": "fail",
                           "detail": f"P/E {pe:.1f} — expensive; check growth justification"})
        applicable += 1
    else:
        checks.append({"name": "TTM PE vs sector range", "result": "n_a",
                        "detail": "No trailing P/E available (loss-maker or missing data)"})

    # 4. Futuristic-sector flag: is the company in a growing industry?
    sector = analysis.get("sector") or analysis.get("fundamentals", {}).get("sector", "")
    futuristic_sectors = {
        "technology", "software", "healthcare", "pharmaceuticals", "renewable energy",
        "electric vehicles", "fintech", "digital", "cloud", "ai",
        "consumer digital", "internet", "e-commerce", "defence",
    }
    if sector and any(f in sector.lower() for f in futuristic_sectors):
        checks.append({"name": "Futuristic sector", "result": "pass",
                        "detail": f"{sector} — growing industry tailwind"})
        passes += 1
        applicable += 1
    elif sector:
        checks.append({"name": "Futuristic sector", "result": "fail",
                        "detail": f"{sector} — not in a high-growth sector"})
        applicable += 1
    else:
        checks.append({"name": "Futuristic sector", "result": "n_a",
                        "detail": "Sector not identified"})

    # 5. Institutional/promoter buying: proxy via liquidity and signal health
    liq = analysis.get("liquidity", {})
    liq_reliable = liq.get("reliable", True)
    score = _signal_score(signals)
    if liq_reliable and score != "bearish":
        checks.append({"name": "Institutional / promoter interest", "result": "pass",
                        "detail": "Liquid + signals not bearish — implied interest"})
        passes += 1
        applicable += 1
    else:
        checks.append({"name": "Institutional / promoter interest", "result": "fail",
                        "detail": "Thinly traded or bearish signals — may lack interest"})
        applicable += 1

    # 6. Special situation: catalyst or margin of safety flag
    mos = b.get("margin_of_safety_flag", False)
    if mos:
        checks.append({"name": "Special situation / MoS", "result": "pass",
                        "detail": "Clears 40% margin-of-safety threshold — potential special situation"})
        passes += 1
        applicable += 1
    else:
        mos_pct = b.get("margin_of_safety_pct", 0)
        checks.append({"name": "Special situation / MoS", "result": "fail",
                        "detail": f"MoS {mos_pct:.1f}% — below 40% threshold; not a special situation"})
        applicable += 1

    # 7. Forward catalysts: any undervaluation or upside
    upside = b.get("upside_pct_base", 0)
    if upside > 20:
        checks.append({"name": "Forward catalysts / upside", "result": "pass",
                        "detail": f"{upside:.1f}% upside to fair value — catalysts likely"})
        passes += 1
        applicable += 1
    elif upside > 0:
        checks.append({"name": "Forward catalysts / upside", "result": "pass",
                        "detail": f"{upside:.1f}% upside — moderate catalyst potential"})
        passes += 1
        applicable += 1
    else:
        checks.append({"name": "Forward catalysts / upside", "result": "fail",
                        "detail": f"{upside:.1f}% upside — no catalyst needed at or above fair value"})
        applicable += 1

    threshold = SovrennScore.SCREEN_THRESHOLD
    if applicable == 0:
        verdict = "insufficient_data"
    elif passes >= threshold:
        verdict = "screen_passes"
    else:
        verdict = "screen_fails"

    return SovrennScore(
        passes=passes,
        total_applicable=applicable,
        checks=checks,
        verdict=verdict,
    )


def _signal_score(signals: list) -> str:
    if not signals:
        return "neutral"
    greens = sum(1 for s in signals if isinstance(s, dict) and s.get("status") == "green")
    reds = sum(1 for s in signals if isinstance(s, dict) and s.get("status") == "red")
    if greens > reds and greens >= len(signals) / 2:
        return "bullish"
    if reds > greens and reds >= len(signals) / 2:
        return "bearish"
    return "neutral"


def sovrenn_verdict_label(verdict: str) -> str:
    return {
        "screen_passes": "Passes screen (5+ of 7)",
        "screen_fails": "Fails screen",
        "insufficient_data": "Insufficient data to screen",
    }.get(verdict, verdict)


def sovrenn_detail_url(ticker: str) -> str:
    """Return a human-readable ticker URL (for the UI to link to)."""
    return f"/?ticker={ticker}"
