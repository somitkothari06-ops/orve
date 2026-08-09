"""Golden-rule guard: the LLM writes words, never numbers.

Every number the model emits must trace back to a figure we computed in
Python and handed it. This module extracts the numbers from the generated
narrative and checks each against the provided inputs, flagging any that
don't match. It's a safety net behind the prompt instruction — if the model
ever invents a number, this catches it instead of letting it slip into the UI.

Deliberately conservative about what counts as a "number to verify" so it
doesn't flag prose like "four sections" or a 2-in-3 odds figure: it checks
the numeric tokens that look like financial figures (decimals, thousands-
separated integers, percentages, multi-digit numbers).
"""

import re
from dataclasses import dataclass

# Matches numbers like 1,041.20  13.70  40.1%  4.55  950.99  42  (with optional
# surrounding currency words handled by stripping non-digits before compare).
_NUMBER_RE = re.compile(r"\d(?:[\d,]*\d)?(?:\.\d+)?")

# Small integers and obvious non-financial tokens we don't treat as claims to
# verify (section counts, "2-in-3", single-digit list items, 4-digit years).
_IGNORE_VALUES = set(range(0, 16)) | {30, 70}  # counts, months, periods, RSI thresholds


def _to_float(token: str) -> float | None:
    cleaned = token.replace(",", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _extract_numbers(text: str) -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    for match in _NUMBER_RE.finditer(text):
        value = _to_float(match.group())
        if value is not None:
            out.append((match.group(), value))
    return out


def _is_year(value: float) -> bool:
    return value.is_integer() and 1900 <= value <= 2100


@dataclass
class GuardResult:
    ok: bool
    unverified: list[str]  # raw number tokens from the narrative with no source


def verify_narrative_numbers(
    narrative: str,
    computed_numbers: dict,
    rel_tolerance: float = 0.005,
) -> GuardResult:
    """Return any numbers in `narrative` that don't match a provided input.

    A narrative number is considered verified if it equals (within a small
    relative tolerance) any number appearing in the computed_numbers values.
    """
    # Build the set of legitimate source numbers from the inputs we handed the LLM.
    source_numbers: list[float] = []
    for value in computed_numbers.values():
        for _, num in _extract_numbers(str(value)):
            source_numbers.append(num)

    def matches_a_source(value: float) -> bool:
        for src in source_numbers:
            if src == value:
                return True
            scale = max(abs(src), abs(value), 1e-9)
            if abs(src - value) / scale <= rel_tolerance:
                return True
        return False

    unverified: list[str] = []
    seen: set[str] = set()
    for token, value in _extract_numbers(narrative):
        if value in _IGNORE_VALUES or _is_year(value):
            continue
        if matches_a_source(value):
            continue
        if token not in seen:
            seen.add(token)
            unverified.append(token)

    return GuardResult(ok=len(unverified) == 0, unverified=unverified)
