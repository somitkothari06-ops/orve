"""ORVE Intelligence Layer — computes the ORVE Score and red-flag analysis.

The ORVE Score is a 0-100 composite that answers: "is this stock worth a closer
look right now?"  It has four pillars:

  Value   (30%) — how cheap is the stock relative to its fair value?
  Quality (30%) — is this a good business? (ROCE, ROE, margins)
  Safety  (25%) — is the balance sheet solid? (debt, promoter commitment)
  Growth  (15%) — are revenues and profits expanding?

Each pillar is scored 0-100, then weighted.  Missing data → that sub-component
scores at a neutral 50 rather than penalising the stock for something we don't know.

On top of the score we run a 9-point Financial Health Check (adapted from the
Piotroski F-Score using data available from screener.in) and flag specific red /
green signals the user should know about regardless of the overall score.
"""

from __future__ import annotations

from typing import Any


# ─── helpers ─────────────────────────────────────────────────────────────────

def _safe(v) -> float | None:
    try:
        f = float(v)
        return f if f == f else None  # NaN guard
    except (TypeError, ValueError):
        return None


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _lerp_score(v: float, lo_val: float, hi_val: float, lo_score: float = 0, hi_score: float = 100) -> float:
    """Linear interpolation between two anchor (value → score) pairs, clamped."""
    if hi_val == lo_val:
        return (lo_score + hi_score) / 2
    t = (v - lo_val) / (hi_val - lo_val)
    return _clamp(lo_score + t * (hi_score - lo_score), 0, 100)


def _yoy_pct(series: list) -> float | None:
    """Year-over-year growth rate from a newest-first series."""
    if not series or len(series) < 2:
        return None
    v0, v1 = _safe(series[0]), _safe(series[1])
    if v0 is None or v1 is None or v1 == 0:
        return None
    return (v0 - v1) / abs(v1) * 100


def _cagr(series: list) -> float | None:
    """CAGR from a newest-first series (uses first and last non-None value)."""
    vals = [_safe(x) for x in series if _safe(x) is not None]
    if len(vals) < 2:
        return None
    n = len(vals) - 1
    # CAGR is undefined if either endpoint is non-positive (a fractional power of a
    # negative base is complex; a zero/negative base is meaningless for growth).
    if vals[-1] <= 0 or vals[0] <= 0:
        return None
    return ((vals[0] / vals[-1]) ** (1 / n) - 1) * 100


def _mean(vals: list[float]) -> float | None:
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def _stdev(vals: list[float]) -> float | None:
    vals = [v for v in vals if v is not None]
    if len(vals) < 2:
        return None
    m = sum(vals) / len(vals)
    var = sum((v - m) ** 2 for v in vals) / (len(vals) - 1)
    return var ** 0.5


# ─── pillar: Value ───────────────────────────────────────────────────────────

def _value_pillar(analysis: dict) -> tuple[float, list[dict]]:
    signals = []
    scores = []

    blended = analysis.get("blended") or {}
    upside = _safe(blended.get("upside_pct_base"))
    if upside is not None:
        # 40 %+ upside → 100; 0 % → 60; -40 % → 0
        s = _lerp_score(upside, -40, 40, 0, 100)
        scores.append((s, 1.0))
        if upside >= 40:
            signals.append({"label": f"+{upside:.0f}% upside to fair value", "type": "green"})
        elif upside >= 15:
            signals.append({"label": f"+{upside:.0f}% upside to fair value", "type": "neutral"})
        elif upside >= 0:
            signals.append({"label": f"Only +{upside:.0f}% upside — limited margin", "type": "warn"})
        else:
            signals.append({"label": f"{upside:.0f}% — stock appears overvalued", "type": "red"})
    else:
        signals.append({"label": "Fair-value range unavailable", "type": "neutral"})

    mos = _safe(blended.get("margin_of_safety_pct"))
    if mos is not None:
        if mos >= 40:
            signals.append({"label": f"{mos:.0f}% margin of safety — strong cushion", "type": "green"})
        elif mos >= 20:
            signals.append({"label": f"{mos:.0f}% margin of safety — adequate", "type": "neutral"})
        else:
            signals.append({"label": f"{mos:.0f}% margin of safety — thin", "type": "warn"})

    fund = analysis.get("fundamentals") or {}
    pe = _safe(fund.get("trailing_pe"))
    sm = analysis.get("_sector_medians")
    if pe is not None and pe > 0:
        # If we have sector median PE, use it to contextualise the absolute valuation
        med_pe = sm.get("median_pe") if sm else None
        if med_pe and med_pe > 0:
            pe_vs_sector = (pe - med_pe) / med_pe * 100
            if pe_vs_sector < -15:
                s_pe = 85
                signals.append({"label": f"P/E {pe:.1f}× — {abs(pe_vs_sector):.0f}% cheaper than {sm['sector']} sector median ({med_pe:.0f}×)", "type": "green"})
            elif pe_vs_sector < 15:
                s_pe = 60
                signals.append({"label": f"P/E {pe:.1f}× — in line with {sm['sector']} sector ({med_pe:.0f}× median)", "type": "neutral"})
            elif pe_vs_sector < 40:
                s_pe = 35
                signals.append({"label": f"P/E {pe:.1f}× — {pe_vs_sector:.0f}% premium to {sm['sector']} sector median", "type": "warn"})
            else:
                s_pe = 10
                signals.append({"label": f"P/E {pe:.1f}× — {pe_vs_sector:.0f}% premium to sector, needs extraordinary growth to justify", "type": "red"})
        else:
            if pe < 15:
                s_pe = 90
                signals.append({"label": f"P/E {pe:.1f}× — value territory", "type": "green"})
            elif pe < 25:
                s_pe = 65
                signals.append({"label": f"P/E {pe:.1f}× — fair", "type": "neutral"})
            elif pe < 40:
                s_pe = 40
                signals.append({"label": f"P/E {pe:.1f}× — moderately expensive", "type": "warn"})
            else:
                s_pe = 15
                signals.append({"label": f"P/E {pe:.1f}× — expensive", "type": "red"})
        scores.append((s_pe, 0.5))

    if not scores:
        return 50.0, signals

    total_w = sum(w for _, w in scores)
    score = sum(s * w for s, w in scores) / total_w
    return round(score, 1), signals


# ─── pillar: Quality ─────────────────────────────────────────────────────────

def _quality_pillar(analysis: dict, fin: dict | None) -> tuple[float, list[dict]]:
    signals = []
    scores = []

    fund = analysis.get("fundamentals") or {}
    fundamentals_raw = {}
    if fin:
        fundamentals_raw = fin  # financials_raw — series data
    # fundamentals_raw comes from screener's top-ratios; we receive it separately below

    # ROCE — primary quality signal
    roce = None
    if analysis.get("_screener_fundamentals_raw"):
        roce = _safe(analysis["_screener_fundamentals_raw"].get("roce_pct"))
    if roce is None:
        roce = _safe(fund.get("return_on_equity"))  # fallback: use ROE as proxy
        is_proxy = True
    else:
        is_proxy = False

    if roce is not None:
        label = "ROE (proxy)" if is_proxy else "ROCE"
        if roce >= 20:
            scores.append((95, 1.0))
            signals.append({"label": f"{label} {roce:.1f}% — excellent capital efficiency", "type": "green"})
        elif roce >= 15:
            scores.append((75, 1.0))
            signals.append({"label": f"{label} {roce:.1f}% — good", "type": "green"})
        elif roce >= 10:
            scores.append((50, 1.0))
            signals.append({"label": f"{label} {roce:.1f}% — acceptable", "type": "neutral"})
        else:
            scores.append((20, 1.0))
            signals.append({"label": f"{label} {roce:.1f}% — poor capital efficiency", "type": "red"})

    roe = _safe(fund.get("return_on_equity"))
    if roe is not None:
        roe_pct = roe * 100 if abs(roe) < 5 else roe  # yfinance gives 0-1, screener gives %, normalise
        if roe_pct >= 18:
            scores.append((90, 0.8))
            signals.append({"label": f"ROE {roe_pct:.1f}% — strong returns for shareholders", "type": "green"})
        elif roe_pct >= 12:
            scores.append((60, 0.8))
            signals.append({"label": f"ROE {roe_pct:.1f}% — decent", "type": "neutral"})
        elif roe_pct >= 0:
            scores.append((30, 0.8))
            signals.append({"label": f"ROE {roe_pct:.1f}% — low returns", "type": "warn"})
        else:
            scores.append((0, 0.8))
            signals.append({"label": f"ROE {roe_pct:.1f}% — negative (loss-making)", "type": "red"})

    # Sector-relative context for ROE / ROCE
    sm = analysis.get("_sector_medians")
    if sm and sm.get("n", 0) >= 3:
        med_roe = sm.get("median_roe")
        med_roce = sm.get("median_roce")
        # Add a sector-relative signal, but don't create a new score component —
        # just augment the existing signals list to inform the user.
        fund_roe = _safe(analysis.get("fundamentals", {}).get("return_on_equity"))
        if fund_roe is not None and abs(fund_roe) < 5:
            fund_roe *= 100
        if fund_roe is not None and med_roe is not None:
            pct_vs = (fund_roe - med_roe) / abs(med_roe) * 100 if med_roe != 0 else 0
            if pct_vs > 20:
                signals.append({"label": f"ROE {pct_vs:.0f}% above {sm['sector']} sector median ({med_roe:.0f}%)", "type": "green"})
            elif pct_vs < -20:
                signals.append({"label": f"ROE {abs(pct_vs):.0f}% below {sm['sector']} sector median ({med_roe:.0f}%)", "type": "warn"})

    # Earnings quality: CFO vs net profit
    if fin:
        cfo_s = fin.get("cfo_series") or []
        profit_s = fin.get("profit_series") or []
        cfo = _safe(cfo_s[0]) if cfo_s else None
        profit = _safe(profit_s[0]) if profit_s else None
        if cfo is not None and profit is not None and profit != 0:
            ratio = cfo / profit
            if ratio >= 1.0:
                scores.append((90, 0.7))
                signals.append({"label": f"Cash earnings cover reported profit {ratio:.1f}× — clean accounts", "type": "green"})
            elif ratio >= 0.7:
                scores.append((60, 0.7))
                signals.append({"label": f"CFO/PAT {ratio:.1f}× — adequate earnings quality", "type": "neutral"})
            else:
                scores.append((15, 0.7))
                signals.append({"label": f"CFO only {ratio:.1f}× of reported profit — earnings quality concern", "type": "red"})

    if not scores:
        return 50.0, signals

    total_w = sum(w for _, w in scores)
    score = sum(s * w for s, w in scores) / total_w
    return round(score, 1), signals


# ─── pillar: Safety ──────────────────────────────────────────────────────────

def _safety_pillar(analysis: dict, screener_result=None) -> tuple[float, list[dict]]:
    signals = []
    scores = []

    fund = analysis.get("fundamentals") or {}
    de = _safe(fund.get("debt_to_equity"))
    is_bank = analysis.get("is_financial_institution", False)

    if is_bank:
        signals.append({"label": "Financial institution — D/E not applicable (use Capital Adequacy Ratio)", "type": "neutral"})
        scores.append((70, 1.0))  # neutral for banks
    elif de is not None:
        de_norm = de / 100 if de > 5 else de  # yfinance returns %, normalise to ratio
        if de_norm <= 0.3:
            scores.append((100, 1.0))
            signals.append({"label": f"D/E {de_norm:.2f} — almost debt-free", "type": "green"})
        elif de_norm <= 0.7:
            scores.append((80, 1.0))
            signals.append({"label": f"D/E {de_norm:.2f} — conservative leverage", "type": "green"})
        elif de_norm <= 1.0:
            scores.append((55, 1.0))
            signals.append({"label": f"D/E {de_norm:.2f} — moderate debt", "type": "neutral"})
        elif de_norm <= 2.0:
            scores.append((25, 1.0))
            signals.append({"label": f"D/E {de_norm:.2f} — high leverage", "type": "red"})
        else:
            scores.append((0, 1.0))
            signals.append({"label": f"D/E {de_norm:.2f} — dangerously leveraged", "type": "red"})

    # Promoter holding
    promoter_holding = None
    if screener_result is not None:
        try:
            ph = getattr(screener_result, "promoter_holding_pct", None)
            if ph is not None:
                promoter_holding = _safe(ph.value if hasattr(ph, "value") else ph)
        except Exception:
            pass

    if promoter_holding is not None:
        if promoter_holding >= 60:
            scores.append((90, 0.7))
            signals.append({"label": f"Promoter holding {promoter_holding:.1f}% — strong skin in game", "type": "green"})
        elif promoter_holding >= 40:
            scores.append((65, 0.7))
            signals.append({"label": f"Promoter holding {promoter_holding:.1f}%", "type": "neutral"})
        elif promoter_holding >= 20:
            scores.append((35, 0.7))
            signals.append({"label": f"Promoter holding low at {promoter_holding:.1f}%", "type": "warn"})
        else:
            scores.append((10, 0.7))
            signals.append({"label": f"Very low promoter holding {promoter_holding:.1f}% — management alignment risk", "type": "red"})

    # Promoter pledge — a serious governance / distress signal in Indian markets.
    pledged = None
    fr = analysis.get("_screener_fundamentals_raw") or {}
    if fr.get("pledged_pct") is not None:
        pledged = _safe(fr.get("pledged_pct"))
    if pledged is not None:
        if pledged <= 1:
            scores.append((90, 0.6))
            signals.append({"label": "No promoter shares pledged — clean", "type": "green"})
        elif pledged <= 15:
            scores.append((50, 0.6))
            signals.append({"label": f"{pledged:.0f}% of promoter holding pledged — watch", "type": "warn"})
        elif pledged <= 40:
            scores.append((20, 0.6))
            signals.append({"label": f"{pledged:.0f}% promoter pledge — elevated governance risk", "type": "red"})
        else:
            scores.append((0, 0.6))
            signals.append({"label": f"{pledged:.0f}% promoter pledge — severe distress signal", "type": "red"})

    # Cash coverage: total cash vs total debt
    cash = _safe(fund.get("total_cash"))
    debt = _safe(fund.get("total_debt"))
    if cash is not None and debt is not None and debt > 0:
        coverage = cash / debt
        if coverage >= 1.0:
            scores.append((95, 0.5))
            signals.append({"label": "Cash exceeds total debt — net cash company", "type": "green"})
        elif coverage >= 0.5:
            scores.append((65, 0.5))
            signals.append({"label": f"Cash covers {coverage*100:.0f}% of debt", "type": "neutral"})
        else:
            scores.append((30, 0.5))
            signals.append({"label": f"Cash covers only {coverage*100:.0f}% of debt", "type": "warn"})

    if not scores:
        return 50.0, signals

    total_w = sum(w for _, w in scores)
    score = sum(s * w for s, w in scores) / total_w
    return round(score, 1), signals


# ─── pillar: Growth ──────────────────────────────────────────────────────────

def _growth_pillar(analysis: dict, fin: dict | None) -> tuple[float, list[dict]]:
    signals = []
    scores = []

    fund = analysis.get("fundamentals") or {}

    rev_cagr = _safe(fund.get("revenue_cagr_3y"))
    if rev_cagr is not None and abs(rev_cagr) < 3:
        rev_cagr *= 100  # yfinance gives a fraction (0.16 = 16%); screener fallback is already %
    if rev_cagr is None and fin:
        rev_cagr = _cagr(fin.get("sales_series") or [])
    if rev_cagr is not None:
        if rev_cagr >= 20:
            scores.append((95, 1.0))
            signals.append({"label": f"Revenue growing at {rev_cagr:.1f}% CAGR — high growth", "type": "green"})
        elif rev_cagr >= 10:
            scores.append((70, 1.0))
            signals.append({"label": f"Revenue CAGR {rev_cagr:.1f}% — steady growth", "type": "green"})
        elif rev_cagr >= 0:
            scores.append((45, 1.0))
            signals.append({"label": f"Revenue CAGR {rev_cagr:.1f}% — slow growth", "type": "warn"})
        else:
            scores.append((0, 1.0))
            signals.append({"label": f"Revenue shrinking at {rev_cagr:.1f}% CAGR", "type": "red"})

    earn_cagr = _safe(fund.get("earnings_cagr_3y"))
    if earn_cagr is not None and abs(earn_cagr) < 3:
        earn_cagr *= 100
    if earn_cagr is None and fin:
        earn_cagr = _cagr(fin.get("profit_series") or [])
    if earn_cagr is not None:
        if earn_cagr >= 20:
            scores.append((95, 1.0))
            signals.append({"label": f"Profit growing {earn_cagr:.1f}% CAGR — strong earnings power", "type": "green"})
        elif earn_cagr >= 10:
            scores.append((70, 1.0))
            signals.append({"label": f"Profit CAGR {earn_cagr:.1f}%", "type": "neutral"})
        elif earn_cagr >= 0:
            scores.append((40, 1.0))
            signals.append({"label": f"Profit CAGR {earn_cagr:.1f}% — marginal growth", "type": "warn"})
        else:
            scores.append((5, 1.0))
            signals.append({"label": f"Profit declining at {earn_cagr:.1f}% CAGR", "type": "red"})

    # Recent momentum: YoY
    if fin:
        rev_yoy = _yoy_pct(fin.get("sales_series") or [])
        if rev_yoy is not None and abs(rev_yoy) > 1:
            if rev_yoy >= 15:
                scores.append((85, 0.5))
                signals.append({"label": f"Latest year revenue +{rev_yoy:.0f}% YoY — accelerating", "type": "green"})
            elif rev_yoy >= 0:
                scores.append((55, 0.5))
                signals.append({"label": f"Revenue +{rev_yoy:.0f}% last year", "type": "neutral"})
            else:
                scores.append((15, 0.5))
                signals.append({"label": f"Revenue fell {rev_yoy:.0f}% last year", "type": "red"})

    if not scores:
        return 50.0, signals

    total_w = sum(w for _, w in scores)
    score = sum(s * w for s, w in scores) / total_w
    return round(score, 1), signals


# ─── pillar: Moat (durability of competitive advantage) ──────────────────────

def _moat_pillar(analysis: dict, fin: dict | None) -> tuple[float, list[dict]]:
    """A moat is a competitive advantage that competitors *can't* erode. It has
    quantitative fingerprints, computed here from multi-year data:
      1. Persistently high ROCE  — returns competitors can't compete away
      2. Stable operating margins — pricing power / cost discipline
      3. Revenue that rarely declines — durable demand
    No LLM guessing — every sub-signal is grounded in reported financials."""
    signals = []
    scores = []

    if not fin:
        return 50.0, [{"label": "Multi-year data unavailable — moat not assessed", "type": "neutral"}]

    # 1. ROCE persistence — how high is return on capital, sustained?
    fr = analysis.get("_screener_fundamentals_raw") or {}
    roce = _safe(fr.get("roce_pct"))
    if roce is not None:
        if roce >= 25:
            scores.append((95, 1.0))
            signals.append({"label": f"ROCE {roce:.0f}% — high returns signal a strong moat", "type": "green"})
        elif roce >= 15:
            scores.append((70, 1.0))
            signals.append({"label": f"ROCE {roce:.0f}% — decent competitive position", "type": "green"})
        elif roce >= 10:
            scores.append((45, 1.0))
            signals.append({"label": f"ROCE {roce:.0f}% — modest, commodity-like economics", "type": "warn"})
        else:
            scores.append((15, 1.0))
            signals.append({"label": f"ROCE {roce:.0f}% — no evidence of a moat", "type": "red"})

    # 2. Operating-margin stability (pricing power). Use OPM% series if present,
    #    else derive margin from op-profit / sales.
    opm_series = [_safe(x) for x in (fin.get("opm_series") or [])]
    opm_series = [x for x in opm_series if x is not None]
    if len(opm_series) < 4:
        op_s = [_safe(x) for x in (fin.get("op_profit_series") or [])]
        sa_s = [_safe(x) for x in (fin.get("sales_series") or [])]
        opm_series = [
            (op / sa * 100) for op, sa in zip(op_s, sa_s)
            if op is not None and sa is not None and sa > 0
        ]
    if len(opm_series) >= 4:
        recent = opm_series[:6]
        m = _mean(recent)
        sd = _stdev(recent)
        if m is not None and sd is not None and m > 0:
            cv = sd / abs(m)  # coefficient of variation — lower = more stable
            if cv <= 0.15 and m >= 15:
                scores.append((90, 0.9))
                signals.append({"label": f"Operating margin steady near {m:.0f}% — real pricing power", "type": "green"})
            elif cv <= 0.30:
                scores.append((60, 0.9))
                signals.append({"label": f"Margins fairly stable (~{m:.0f}%)", "type": "neutral"})
            else:
                scores.append((25, 0.9))
                signals.append({"label": f"Margins volatile ({m:.0f}% ± {sd:.0f}) — little pricing power", "type": "warn"})

    # 3. Revenue durability — how often has revenue actually declined?
    sales = [_safe(x) for x in (fin.get("sales_series") or []) if _safe(x) is not None]
    if len(sales) >= 4:
        # series is newest-first; count year-on-year declines
        declines = sum(1 for i in range(len(sales) - 1) if sales[i] < sales[i + 1])
        yrs = len(sales) - 1
        if declines == 0:
            scores.append((90, 0.7))
            signals.append({"label": f"Revenue grew every year for {yrs} years — durable demand", "type": "green"})
        elif declines <= max(1, yrs // 4):
            scores.append((60, 0.7))
            signals.append({"label": f"Revenue declined in {declines} of {yrs} years — mostly resilient", "type": "neutral"})
        else:
            scores.append((25, 0.7))
            signals.append({"label": f"Revenue fell in {declines} of {yrs} years — cyclical / fragile", "type": "warn"})

    if not scores:
        return 50.0, signals

    total_w = sum(w for _, w in scores)
    score = sum(s * w for s, w in scores) / total_w
    return round(score, 1), signals


# ─── Financial Health Check (9-point Piotroski-style) ────────────────────────

def _financial_health_check(analysis: dict, fin: dict | None) -> dict:
    """9-point check. Returns score (0-9), max, and list of checks."""
    checks = []
    total = 0

    fund = analysis.get("fundamentals") or {}

    def _check(name: str, passed: bool | None, detail_pass: str, detail_fail: str):
        nonlocal total
        if passed is None:
            checks.append({"name": name, "passed": None, "detail": "Data unavailable", "skipped": True})
            return
        checks.append({"name": name, "passed": passed, "detail": detail_pass if passed else detail_fail, "skipped": False})
        if passed:
            total += 1

    if fin:
        profit_s = fin.get("profit_series") or []
        sales_s = fin.get("sales_series") or []
        cfo_s = fin.get("cfo_series") or []
        borrow_s = fin.get("borrowings_series") or []
        p0 = _safe(profit_s[0]) if profit_s else None
        p1 = _safe(profit_s[1]) if len(profit_s) > 1 else None
        s0 = _safe(sales_s[0]) if sales_s else None
        s1 = _safe(sales_s[1]) if len(sales_s) > 1 else None
        c0 = _safe(cfo_s[0]) if cfo_s else None
        c1 = _safe(cfo_s[1]) if len(cfo_s) > 1 else None
        b0 = _safe(fin.get("borrowings_cr"))
        b1 = _safe(borrow_s[1]) if len(borrow_s) > 1 else None

        _check("Profitable last year", None if p0 is None else p0 > 0,
               "Net profit positive", "Reported a net loss last year")
        _check("Operating cash flow positive", None if c0 is None else c0 > 0,
               "Operating CF positive — real cash is coming in", "Negative operating cash flow")
        _check("Profit growing YoY", None if (p0 is None or p1 is None) else p0 > p1,
               "Net profit grew year-on-year", "Net profit fell year-on-year")
        _check("Revenue growing YoY", None if (s0 is None or s1 is None) else s0 > s1,
               "Revenue grew year-on-year", "Revenue fell year-on-year")
        if c0 is not None and p0 is not None and p0 != 0:
            accruals_ok = c0 > p0 * 0.7  # CFO ≥ 70% of net profit
            _check("Earnings quality (CFO ≥ PAT)", accruals_ok,
                   f"CFO ₹{c0:.0f}Cr ≥ PAT — profits backed by cash", f"CFO only {c0/p0*100:.0f}% of PAT — high accruals")
        else:
            _check("Earnings quality (CFO ≥ PAT)", None, "", "")

        if b0 is not None and b1 is not None:
            debt_falling = b0 <= b1 * 1.05  # allow 5% tolerance for minor drawdowns
            _check("Debt stable / declining", debt_falling,
                   "Borrowings not increasing significantly", f"Borrowings grew ₹{b0-b1:.0f}Cr last year")
        else:
            _check("Debt stable / declining", None, "", "")
    else:
        for name in ["Profitable last year", "Operating cash flow positive",
                     "Profit growing YoY", "Revenue growing YoY",
                     "Earnings quality (CFO ≥ PAT)", "Debt stable / declining"]:
            _check(name, None, "", "")

    roe = _safe(fund.get("return_on_equity"))
    roe_pct = (roe * 100 if roe is not None and abs(roe) < 5 else roe) if roe is not None else None
    if roe_pct is None:
        _check("ROE ≥ 12%", None, "", "")
    else:
        _check("ROE ≥ 12%", roe_pct >= 12,
               f"ROE {roe_pct:.1f}% ≥ 12% threshold", f"ROE {roe_pct:.1f}% below 12% threshold")

    de = _safe(fund.get("debt_to_equity"))
    de_norm = (de / 100 if de is not None and de > 5 else de) if de is not None else None
    is_bank = analysis.get("is_financial_institution", False)
    if is_bank:
        _check("Leverage acceptable", True, "Financial institution — leverage metric not applicable", "")
    elif de_norm is None:
        _check("D/E ≤ 1.0", None, "", "")
    else:
        _check("D/E ≤ 1.0", de_norm <= 1.0,
               f"D/E {de_norm:.2f} within safe limits", f"D/E {de_norm:.2f} exceeds 1.0")

    blended = analysis.get("blended") or {}
    upside = _safe(blended.get("upside_pct_base"))
    if upside is None:
        _check("Upside to fair value", None, "", "")
    else:
        _check("Upside to fair value", upside >= 0,
               f"Stock trades below estimated fair value (+{upside:.0f}%)", f"Stock appears overvalued ({upside:.0f}% to fair value)")

    scored = [c for c in checks if not c.get("skipped")]
    max_score = len(scored)
    return {"score": total, "max": max_score, "checks": checks}


# ─── Red / Green flags ───────────────────────────────────────────────────────

def _extract_flags(analysis: dict, fin: dict | None, pillars: dict) -> tuple[list[str], list[str], list[str]]:
    """Returns (red, green, critical). `critical` is the subset of red flags
    that veto BUY/WATCH outright — marked HERE at creation so the veto can
    never silently break if a flag's wording changes."""
    red = []
    green = []
    critical = []

    def _red(msg: str, *, is_critical: bool = False) -> None:
        red.append(msg)
        if is_critical:
            critical.append(msg)

    fund = analysis.get("fundamentals") or {}
    blended = analysis.get("blended") or {}

    upside = _safe(blended.get("upside_pct_base"))
    mos = _safe(blended.get("margin_of_safety_pct"))
    if mos is not None and mos >= 40:
        green.append(f"Strong margin of safety ({mos:.0f}%) — large cushion against downside")
    if upside is not None and upside < -20:
        _red(f"Stock appears {abs(upside):.0f}% overvalued — risk of price correction")

    de = _safe(fund.get("debt_to_equity"))
    de_norm = (de / 100 if de is not None and de > 5 else de) if de is not None else None
    if de_norm is not None and de_norm > 2.0 and not analysis.get("is_financial_institution"):
        _red(f"Dangerously high leverage (D/E {de_norm:.1f}×) — debt servicing risk", is_critical=True)

    fr = analysis.get("_screener_fundamentals_raw") or {}
    pledged = _safe(fr.get("pledged_pct"))
    if pledged is not None and pledged > 15:
        _red(f"{pledged:.0f}% of promoter shares pledged — governance / distress risk")

    if fin:
        cfo_s = fin.get("cfo_series") or []
        profit_s = fin.get("profit_series") or []
        c0 = _safe(cfo_s[0]) if cfo_s else None
        p0 = _safe(profit_s[0]) if profit_s else None

        if c0 is not None and c0 < 0:
            _red("Negative operating cash flow — company burning cash", is_critical=True)
        if p0 is not None and p0 < 0:
            _red("Loss-making company — no earnings base for valuation", is_critical=True)

        # 3-year profit trend
        profits = [_safe(x) for x in profit_s[:3] if _safe(x) is not None]
        if len(profits) == 3 and profits[0] < profits[1] < profits[2]:
            _red("Profits declining for 3 consecutive years — deteriorating fundamentals", is_critical=True)

        earn_cagr = _cagr(profit_s)
        if earn_cagr is not None and earn_cagr >= 20:
            green.append(f"Earnings compounding at {earn_cagr:.0f}% CAGR — strong growth engine")

        rev_cagr = _cagr(fin.get("sales_series") or [])
        if rev_cagr is not None and rev_cagr >= 20:
            green.append(f"Revenue growing {rev_cagr:.0f}% CAGR — business expanding fast")

    roe = _safe(fund.get("return_on_equity"))
    roe_pct = (roe * 100 if roe is not None and abs(roe) < 5 else roe) if roe is not None else None
    if roe_pct is not None and roe_pct >= 20:
        green.append(f"ROE {roe_pct:.0f}% — excellent returns for shareholders")

    return red, green, critical


# ─── Verdict ─────────────────────────────────────────────────────────────────

def _verdict(score: float, critical_flags: list[str], confidence_level: str | None = None) -> str:
    """BUY / WATCH / AVOID.

    Two hard rules on top of the score thresholds:
    1. Any critical flag (cash burn, loss-making, 3yr profit decline, dangerous
       leverage) vetoes to AVOID regardless of score — structured flags from
       _extract_flags, not string matching.
    2. Confidence gates conviction: with <50% of tracked inputs available
       (level "low"), a would-be BUY is capped at WATCH. We never make our
       highest-conviction call on thin data — the whole point of the product.
    """
    if critical_flags:
        return "AVOID"
    if score >= 70:
        return "WATCH" if confidence_level == "low" else "BUY"
    if score >= 50:
        return "WATCH"
    return "AVOID"


# ─── Data confidence ─────────────────────────────────────────────────────────

def _data_confidence(analysis: dict, fin: dict | None) -> dict | None:
    """Assess how many of the tracked inputs are present for scoring. Returns
    a dict with level, counts, and missing-list, or None on failure (frontend
    hides the badge when absent)."""
    try:
        blended = analysis.get("blended") or {}
        fund = analysis.get("fundamentals") or {}

        checks = {
            "Fair-value / upside": _safe(blended.get("upside_pct_base")) is not None,
            "P/E ratio": _safe(fund.get("trailing_pe")) is not None,
            "ROCE": (analysis.get("_screener_fundamentals_raw") or {}).get("roce_pct") is not None,
            "ROE": _safe(fund.get("return_on_equity")) is not None,
        }

        # Multi-year financial series (need ≥3 years)
        if fin:
            sales = fin.get("sales_series") or []
            profit = fin.get("profit_series") or []
            cfo = fin.get("cfo_series") or []
            checks["Multi-year revenue (≥3yr)"] = len([_safe(x) for x in sales if _safe(x) is not None]) >= 3
            checks["Multi-year profit (≥3yr)"] = len([_safe(x) for x in profit if _safe(x) is not None]) >= 3
            checks["Multi-year cash flow (≥3yr)"] = len([_safe(x) for x in cfo if _safe(x) is not None]) >= 3
        else:
            checks["Multi-year revenue (≥3yr)"] = False
            checks["Multi-year profit (≥3yr)"] = False
            checks["Multi-year cash flow (≥3yr)"] = False

        # Promoter / pledge data
        fr = analysis.get("_screener_fundamentals_raw") or {}
        checks["Promoter / pledge data"] = fr.get("pledged_pct") is not None

        # Sector peer context
        sm = analysis.get("_sector_medians")
        checks["Sector peers (≥3)"] = sm is not None and sm.get("n", 0) >= 3

        # Operating-margin series for moat
        if fin:
            opm = fin.get("opm_series") or []
            checks["Multi-year margins"] = len([_safe(x) for x in opm if _safe(x) is not None]) >= 4
        else:
            checks["Multi-year margins"] = False

        inputs_total = len(checks)
        inputs_used = sum(1 for v in checks.values() if v)
        missing = [label for label, present in checks.items() if not present]

        ratio = inputs_used / inputs_total if inputs_total else 0
        if ratio >= 0.8:
            level = "high"
        elif ratio >= 0.5:
            level = "medium"
        else:
            level = "low"

        return {
            "level": level,
            "inputs_used": inputs_used,
            "inputs_total": inputs_total,
            "missing": missing,
        }
    except Exception:
        return None


# ─── Thesis drivers & invalidation triggers ──────────────────────────────────

def _thesis_and_triggers(analysis: dict, fin: dict | None, pillars: dict, verdict: str) -> dict:
    """Derive 2-4 drivers (why the thesis stands) and 2-4 triggers (what would
    break it) from already-computed pillar signals and raw data. Never raises."""
    try:
        drivers: list[dict] = []
        triggers: list[dict] = []

        blended = analysis.get("blended") or {}
        fund = analysis.get("fundamentals") or {}
        fr = analysis.get("_screener_fundamentals_raw") or {}

        upside = _safe(blended.get("upside_pct_base"))
        roce = _safe(fr.get("roce_pct"))
        roe = _safe(fund.get("return_on_equity"))
        if roe is not None and abs(roe) < 5:
            roe *= 100
        de = _safe(fund.get("debt_to_equity"))
        if de is not None and de > 5:
            de /= 100
        pledged = _safe(fr.get("pledged_pct"))
        mos = _safe(blended.get("margin_of_safety_pct"))

        # ── Gather signals from pillar results ──────────────────────────
        pillar_signals: list[dict] = []
        for p in (pillars or {}).values():
            sigs = (p.get("signals") or []) if isinstance(p, dict) else []
            for s in sigs:
                if s.get("type") == "green":
                    pillar_signals.append(s)

        # ── Derive drivers from concrete anchors ────────────────────────

        # ROCE driver
        roce_driver = None
        if roce is not None and roce >= 20:
            roce_driver = {
                "label": f"ROCE {roce:.0f}% signals a durable moat",
                "metric": "ROCE", "current": f"{roce:.0f}%",
            }

        # ROE driver
        roe_driver = None
        if roe is not None and roe >= 18:
            roe_driver = {
                "label": f"ROE {roe:.0f}% — strong returns for shareholders",
                "metric": "ROE", "current": f"{roe:.0f}%",
            }

        # Low leverage driver
        de_driver = None
        if de is not None and de <= 0.5:
            de_driver = {
                "label": f"Conservative balance sheet (D/E {de:.2f})",
                "metric": "D/E", "current": f"{de:.2f}",
            }

        # Upside driver
        upside_driver = None
        if upside is not None and upside >= 25:
            upside_driver = {
                "label": f"+{upside:.0f}% upside to fair value — compelling entry",
                "metric": "Upside", "current": f"+{upside:.0f}%",
            }

        # Margin of safety driver
        mos_driver = None
        if mos is not None and mos >= 40:
            mos_driver = {
                "label": f"{mos:.0f}% margin of safety — strong cushion",
                "metric": "Margin of Safety", "current": f"{mos:.0f}%",
            }

        # CFO/PAT driver (earnings quality)
        cfo_pat_driver = None
        if fin:
            cfo_s = fin.get("cfo_series") or []
            profit_s = fin.get("profit_series") or []
            c0 = _safe(cfo_s[0]) if cfo_s else None
            p0 = _safe(profit_s[0]) if profit_s else None
            if c0 is not None and p0 is not None and p0 > 0 and c0 / p0 >= 1.0:
                ratio = c0 / p0
                cfo_pat_driver = {
                    "label": f"Cash earnings cover profit {ratio:.1f}× — clean accounts",
                    "metric": "CFO/PAT", "current": f"{ratio:.1f}×",
                }

        # Revenue durability driver
        rev_driver = None
        if fin:
            sales = [_safe(x) for x in (fin.get("sales_series") or []) if _safe(x) is not None]
            if len(sales) >= 4:
                declines = sum(1 for i in range(len(sales) - 1) if sales[i] < sales[i + 1])
                if declines == 0:
                    rev_driver = {
                        "label": f"Revenue grew every year for {len(sales) - 1} years",
                        "metric": "Revenue Durability", "current": "Never declined",
                    }

        # OPM stability driver
        opm_driver = None
        if fin:
            opm_series = [_safe(x) for x in (fin.get("opm_series") or []) if _safe(x) is not None]
            if len(opm_series) >= 4:
                m = _mean(opm_series)
                sd = _stdev(opm_series)
                if m is not None and sd is not None and m > 0:
                    cv = sd / abs(m)
                    if cv <= 0.15 and m >= 15:
                        opm_driver = {
                            "label": f"Operating margin steady near {m:.0f}% — pricing power",
                            "metric": "OPM Stability", "current": f"{m:.0f}% ± {cv*100:.0f}% CV",
                        }

        # Assemble drivers — pick strongest from concrete anchors + pillar top signals
        candidate_drivers = [
            d for d in [roce_driver, roe_driver, de_driver, upside_driver,
                        mos_driver, cfo_pat_driver, rev_driver, opm_driver]
            if d is not None
        ]
        # Add top green signals from pillars that scored ≥75 but aren't already covered
        used_metrics = {d["metric"] for d in candidate_drivers}
        for s in pillar_signals:
            if len(drivers) >= 4:
                break
            # Extract a metric hint from the label
            metric_hint = s.get("label", "").split("—")[0].split("–")[0].strip()
            if metric_hint not in used_metrics:
                candidate_drivers.append({
                    "label": s.get("label", ""),
                    "metric": metric_hint[:30],
                    "current": "",
                })
                used_metrics.add(metric_hint)

        drivers = candidate_drivers[:4]

        # ── Derive triggers from drivers + universal guards ─────────────
        used_metric_triggers = set()

        if roce_driver and roce is not None:
            threshold = max(15, round(roce * 0.65))
            triggers.append({
                "label": f"ROCE falls below {threshold}%",
                "watch": "ROCE", "threshold": f"< {threshold}%", "severity": "high",
            })
            used_metric_triggers.add("ROCE")

        if de_driver and de is not None:
            triggers.append({
                "label": "D/E rises above 1.0 (leverage re-levers)",
                "watch": "D/E", "threshold": "> 1.0", "severity": "high",
            })
            used_metric_triggers.add("D/E")

        if upside_driver and upside is not None:
            triggers.append({
                "label": "Price rises to within 10% of fair value (thesis becomes fully priced-in)",
                "watch": "Upside", "threshold": "< 10% upside", "severity": "medium",
            })
            used_metric_triggers.add("Upside")

        if cfo_pat_driver:
            triggers.append({
                "label": "CFO/PAT drops below 0.7 (earnings stop converting to cash)",
                "watch": "CFO/PAT", "threshold": "< 0.7", "severity": "medium",
            })
            used_metric_triggers.add("CFO/PAT")

        # Universal governance trigger: promoter pledge
        if pledged is not None:
            pledge_threshold = max(5, round(pledged + 5))
            triggers.append({
                "label": f"Promoter pledge rises above {pledge_threshold}%",
                "watch": "Pledge", "threshold": f"> {pledge_threshold}%", "severity": "high",
            })
        else:
            triggers.append({
                "label": "Promoter pledge crosses 5% (governance risk)",
                "watch": "Pledge", "threshold": "> 5%", "severity": "high",
            })

        # Universal trigger: revenue decline
        if fin:
            sales = [_safe(x) for x in (fin.get("sales_series") or []) if _safe(x) is not None]
            if len(sales) >= 2:
                triggers.append({
                    "label": "Two consecutive years of revenue decline",
                    "watch": "Revenue", "threshold": "YoY decline 2yr", "severity": "high",
                })

        # Summary sentence
        summary_parts = []
        for d in drivers[:2]:
            summary_parts.append(d["label"].split("—")[0].strip().rstrip(" ,"))
        summary = "; ".join(summary_parts) if summary_parts else ""
        if summary:
            summary = summary[0].upper() + summary[1:] + "."
        if summary and verdict:
            if verdict == "BUY":
                summary += f" Thesis rests on these strengths."
            elif verdict == "WATCH":
                summary += f" Monitor triggers for deterioration."
            else:
                summary += f" Risks dominate the thesis."
        if not summary:
            summary = ""

        return {
            "summary": summary,
            "drivers": drivers,
            "triggers": triggers,
        }
    except Exception:
        return {"summary": "", "drivers": [], "triggers": []}


# ─── Public API ──────────────────────────────────────────────────────────────

def _get_sector_medians(sector: str | None) -> dict | None:
    """Look up sector medians from the VEDA ranking DB. Returns None if no
    universe has been run yet — the scoring degrades to absolute thresholds."""
    if not sector:
        return None
    try:
        from app.db.models import VedaRankingSnapshot
        from app.db.session import get_session
        session = get_session()
        try:
            latest = (
                session.query(VedaRankingSnapshot.run_id)
                .order_by(VedaRankingSnapshot.analyzed_at.desc())
                .first()
            )
            if not latest:
                return None
            run_id = latest[0]
            rows = session.query(VedaRankingSnapshot).filter_by(run_id=run_id).all()
            roe_vals, roce_vals, de_vals, pe_vals = [], [], [], []
            for r in rows:
                if r.is_error or not r.raw_analysis:
                    continue
                row_sector = r.sector or (r.raw_analysis.get("fundamentals") or {}).get("sector")
                if row_sector != sector:
                    continue
                fund = r.raw_analysis.get("fundamentals") or {}
                roe = fund.get("return_on_equity")
                if roe is not None:
                    if abs(roe) < 5:
                        roe *= 100
                    roe_vals.append(roe)
                de = fund.get("debt_to_equity")
                if de is not None:
                    if de > 5:
                        de /= 100
                    de_vals.append(de)
                pe = fund.get("trailing_pe")
                if pe is not None and 0 < pe < 200:
                    pe_vals.append(pe)
                roce = ((r.raw_analysis.get("_screener_fundamentals_raw") or {}).get("roce_pct"))
                if roce is not None:
                    roce_vals.append(roce)

            def med(vals):
                if not vals:
                    return None
                s = sorted(vals)
                n = len(s)
                return s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2

            n_stocks = len(roe_vals) or len(pe_vals) or 0
            if n_stocks < 3:
                return None  # not enough peers for meaningful relative scoring

            return {
                "sector": sector,
                "n": n_stocks,
                "median_roe": med(roe_vals),
                "median_roce": med(roce_vals),
                "median_de": med(de_vals),
                "median_pe": med(pe_vals),
            }
        finally:
            session.close()
    except Exception:
        return None


def compute_orve_score(analysis: dict, screener_result=None) -> dict:
    """
    Takes the _run_analysis() dict + optionally a ScreenerResult.
    Returns the full intelligence payload.
    """
    fin: dict | None = None
    if screener_result is not None:
        try:
            fin = getattr(screener_result, "financials_raw", None)
            fundamentals_raw = getattr(screener_result, "fundamentals_raw", None)
            if fundamentals_raw:
                analysis["_screener_fundamentals_raw"] = fundamentals_raw
        except Exception:
            pass

    # Sector-relative context — enriches signals if VEDA universe has been run.
    sector = (analysis.get("fundamentals") or {}).get("sector")
    sector_medians = _get_sector_medians(sector)
    if sector_medians:
        analysis["_sector_medians"] = sector_medians

    v_score, v_signals = _value_pillar(analysis)
    q_score, q_signals = _quality_pillar(analysis, fin)
    s_score, s_signals = _safety_pillar(analysis, screener_result)
    g_score, g_signals = _growth_pillar(analysis, fin)
    m_score, m_signals = _moat_pillar(analysis, fin)

    # Weighted composite
    weights = {"value": 0.25, "quality": 0.22, "safety": 0.20, "growth": 0.13, "moat": 0.20}
    orve_score = round(
        v_score * weights["value"] +
        q_score * weights["quality"] +
        s_score * weights["safety"] +
        g_score * weights["growth"] +
        m_score * weights["moat"],
        1,
    )

    health = _financial_health_check(analysis, fin)
    red_flags, green_flags, critical_flags = _extract_flags(analysis, fin, {})
    data_confidence = _data_confidence(analysis, fin)
    confidence_level = data_confidence.get("level") if data_confidence else None
    verdict = _verdict(orve_score, critical_flags, confidence_level)
    # Surface WHY a high score didn't earn a BUY, so the UI can explain it.
    verdict_capped = (orve_score >= 70 and not critical_flags and verdict == "WATCH")
    thesis = _thesis_and_triggers(analysis, fin, {
        "value":   {"score": v_score, "signals": v_signals},
        "quality": {"score": q_score, "signals": q_signals},
        "moat":    {"score": m_score, "signals": m_signals},
        "safety":  {"score": s_score, "signals": s_signals},
        "growth":  {"score": g_score, "signals": g_signals},
    }, verdict)

    return {
        "orve_score": orve_score,
        "verdict": verdict,
        # True when the score cleared the BUY bar but data confidence was too
        # low to make our highest-conviction call ("would be BUY, but we don't
        # have enough data to say so"). Additive field — UI can explain the cap.
        "verdict_capped_by_confidence": verdict_capped,
        "pillars": {
            "value":   {"score": v_score, "label": "Value",   "weight": 25, "signals": v_signals},
            "quality": {"score": q_score, "label": "Quality", "weight": 22, "signals": q_signals},
            "moat":    {"score": m_score, "label": "Moat",    "weight": 20, "signals": m_signals},
            "safety":  {"score": s_score, "label": "Safety",  "weight": 20, "signals": s_signals},
            "growth":  {"score": g_score, "label": "Growth",  "weight": 13, "signals": g_signals},
        },
        "financial_health": health,
        "red_flags": red_flags,
        "green_flags": green_flags,
        "sector_context": sector_medians,  # None until VEDA universe is run
        "data_confidence": data_confidence,
        "thesis": thesis,
    }
