"""Position sizing engine (Phase 5 §1.3): ¼-Kelly with hard caps.

Inputs: margin of safety (conviction), realized volatility (risk), liquidity,
current concentration. Outputs suggested ₹ and % per name with reasoning.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isnan

MAX_SINGLE_POSITION_PCT = 10.0
MAX_SECTOR_PCT = 25.0
MIN_POSITION_PCT = 2.0
MAX_ILLIQUID_PCT = 3.0


@dataclass
class PositionSizingInput:
    ticker: str
    margin_of_safety_pct: float | None
    annualized_vol: float | None
    liquidity_reliable: bool | None
    portfolio_value: float
    current_position_pct: float = 0.0
    current_sector_pct: float = 0.0


@dataclass
class PositionSizingResult:
    ticker: str
    suggested_pct: float
    suggested_amount: float
    kelly_fraction: float
    hard_cap_applied: str | None
    reasoning: list[str]
    portfolio_value: float

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker,
            "suggested_pct": round(self.suggested_pct, 2),
            "suggested_amount": round(self.suggested_amount, 2),
            "kelly_fraction": round(self.kelly_fraction, 4),
            "hard_cap_applied": self.hard_cap_applied,
            "reasoning": self.reasoning,
            "portfolio_value": round(self.portfolio_value, 2),
        }


def compute_position_size(inp: PositionSizingInput) -> PositionSizingResult:
    """Compute suggested position size using ¼-Kelly."""
    reasoning = []
    caps = []

    if inp.margin_of_safety_pct is not None and inp.annualized_vol is not None and inp.annualized_vol > 0 and not isnan(inp.annualized_vol):
        # Kelly fraction: edge / odds
        # edge = margin_of_safety_pct (as decimal), odds = 1 / vol^2
        edge = inp.margin_of_safety_pct / 100.0
        odds = 1.0 / (inp.annualized_vol ** 2)
        full_kelly = edge * odds if odds > 0 else 0.0
        kelly = full_kelly * 0.25  # ¼-Kelly
        kelly = max(0.0, min(kelly, 1.0))
        reasoning.append(f"Full Kelly: {full_kelly*100:.1f}% → ¼-Kelly: {kelly*100:.1f}% (MoS {inp.margin_of_safety_pct:.1f}%, vol {inp.annualized_vol*100:.1f}%)")
    else:
        kelly = 0.05
        if inp.margin_of_safety_pct is None:
            reasoning.append("MoS not available — using default 5%")
        else:
            reasoning.append(f"Volatility data not available — using default 5%")

    suggested_pct = kelly * 100.0

    # Hard caps
    if inp.liquidity_reliable is False:
        prev = suggested_pct
        suggested_pct = min(suggested_pct, MAX_ILLIQUID_PCT)
        if suggested_pct < prev:
            caps.append(f"Illiquid: capped at {MAX_ILLIQUID_PCT}%")
            reasoning.append(f"Illiquid stock: capped at {MAX_ILLIQUID_PCT}% (was {prev:.1f}%)")

    prev = suggested_pct
    suggested_pct = min(suggested_pct, MAX_SINGLE_POSITION_PCT)
    if suggested_pct < prev:
        caps.append(f"Single position max: {MAX_SINGLE_POSITION_PCT}%")
        reasoning.append(f"Single position max {MAX_SINGLE_POSITION_PCT}% applied (was {prev:.1f}%)")

    prev = suggested_pct
    suggested_pct = max(suggested_pct, MIN_POSITION_PCT)
    if suggested_pct > prev:
        reasoning.append(f"Minimum position {MIN_POSITION_PCT}% applied (was {prev:.1f}%)")

    sector_room = MAX_SECTOR_PCT - inp.current_sector_pct
    if sector_room < suggested_pct and sector_room >= MIN_POSITION_PCT:
        prev = suggested_pct
        suggested_pct = sector_room
        caps.append(f"Sector max: {MAX_SECTOR_PCT}%")
        reasoning.append(f"Sector cap {MAX_SECTOR_PCT}% limits position to {sector_room:.1f}% (was {prev:.1f}%)")
    elif sector_room < MIN_POSITION_PCT:
        suggested_pct = 0
        caps.append(f"Sector at limit")
        reasoning.append(f"Sector already at {MAX_SECTOR_PCT}% limit — no room for additional position")

    suggested_amount = suggested_pct / 100.0 * inp.portfolio_value
    hard_cap = caps[0] if caps else None

    return PositionSizingResult(
        ticker=inp.ticker,
        suggested_pct=round(suggested_pct, 2),
        suggested_amount=round(suggested_amount, 2),
        kelly_fraction=round(kelly, 4),
        hard_cap_applied=hard_cap,
        reasoning=reasoning,
        portfolio_value=inp.portfolio_value,
    )
