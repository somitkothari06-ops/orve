from pydantic import BaseModel


class WeightsInput(BaseModel):
    dcf_weight: float = 0.6
    multiples_weight: float = 0.4
    initial_growth_rate: float = 0.10
    terminal_growth_rate: float = 0.04
    wacc: float = 0.11
    projection_years: int = 5


class AnalyzeRequest(BaseModel):
    ticker: str = "INFY.NS"
    weights: WeightsInput = WeightsInput()


class NarrativeRequest(BaseModel):
    ticker: str = "INFY.NS"
    computed_numbers: dict


class ValuationRequest(BaseModel):
    """The workbench assumption set: an optional archetype override plus
    per-method input overrides (segments, sliders, target multiples). An empty
    dict yields the engine's defaults derived from the data."""

    ticker: str = "INFY.NS"
    assumptions: dict = {}


class ManualEntryRequest(BaseModel):
    """One user-entered figure (Phase 3 §2.1): a segment input, forward EPS,
    peer-average forward P/E, or a fill-in for a missing balance-sheet line.
    `as_of` is an ISO date string; `estimate=True` tags it as a forecast
    rather than a stated fact, per the contract in app/data/contract.py."""

    field: str
    value: float
    as_of: str
    estimate: bool = False
    rationale: str = ""
