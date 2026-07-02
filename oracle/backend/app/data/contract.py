"""The data-layer contract (ORVE roadmap §2 / §4).

Every number that enters ORVE carries where it came from and how trustworthy
it is, in one canonical unit. This module defines the typed wrapper for a
single datum and its provenance. The rules these types enforce:

- Canonical money unit is INR in *absolute rupees* (§4.1). lakh/crore/mn/bn
  exist only in the display formatter, never in stored values or math.
- Every datum has a source, a verification status, and an as_of date (§4.7).
  A company's own disclosure is a *claim to be checked*, never silently a fact.
- Missing is a first-class state (§4.9): value is None with a reason. Missing
  is never coerced to 0, and a missing required input disables its method.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class Source(str, Enum):
    REGULATORY_FILING = "regulatory_filing"
    COMPANY_IR = "company_ir"
    THIRD_PARTY_PUBLIC = "third_party_public"
    MARKET_DATA = "market_data"
    COMPUTED = "computed"
    USER_ENTERED = "user_entered"
    ESTIMATE = "estimate"


class Verification(str, Enum):
    INDEPENDENTLY_VERIFIABLE = "independently_verifiable"
    COMPANY_CLAIM_ONLY = "company_claim_only"
    UNVERIFIABLE = "unverifiable"


class Unit(str, Enum):
    """The canonical unit a datum's value is expressed in. Money is always
    INR absolute rupees; everything else is a dimensionless figure."""

    INR = "INR"          # absolute rupees
    SHARES = "shares"    # absolute share count
    RATIO = "ratio"      # e.g. 0.18 for 18%
    MULTIPLE = "x"       # e.g. 22.0 for 22x
    PER_SHARE = "INR_per_share"


@dataclass(frozen=True)
class Provenance:
    source: Source
    verification: Verification
    as_of: date

    def to_dict(self) -> dict:
        return {
            "source": self.source.value,
            "verification": self.verification.value,
            "as_of": self.as_of.isoformat(),
        }


@dataclass(frozen=True)
class Datum:
    """A single figure in canonical units with provenance.

    value is None when the figure is MISSING; missing_reason says why. Callers
    must check is_missing before using value in math — there is deliberately no
    implicit 0 fallback (§4.9).
    """

    value: float | None
    unit: Unit
    provenance: Provenance
    label: str = ""
    missing_reason: str | None = None

    @property
    def is_missing(self) -> bool:
        return self.value is None

    def require(self) -> float:
        """Return the value, or raise if missing. Used by methods that cannot
        proceed without this input — the caller catches this and renders N/A
        with the reason rather than computing on a fabricated value."""
        if self.value is None:
            raise MissingInput(self.label or "value", self.missing_reason or "no data")
        return self.value

    def to_dict(self) -> dict:
        return {
            "value": self.value,
            "unit": self.unit.value,
            "label": self.label,
            "is_missing": self.is_missing,
            "missing_reason": self.missing_reason,
            "provenance": self.provenance.to_dict(),
        }


class MissingInput(Exception):
    """Raised when a required Datum is missing. Carries the field and reason so
    the UI can show N/A with an explanation instead of a number."""

    def __init__(self, field_name: str, reason: str):
        self.field_name = field_name
        self.reason = reason
        super().__init__(f"{field_name}: {reason}")


def missing(label: str, reason: str, unit: Unit, as_of: date, source: Source = Source.MARKET_DATA) -> Datum:
    """Construct a MISSING datum — a labelled gap, not a zero."""
    return Datum(
        value=None,
        unit=unit,
        provenance=Provenance(source, Verification.UNVERIFIABLE, as_of),
        label=label,
        missing_reason=reason,
    )


def market_datum(value: float | None, label: str, unit: Unit, as_of: date) -> Datum:
    """A figure straight from market data (price, market cap) — independently
    verifiable against the exchange."""
    if value is None:
        return missing(label, "not reported by data provider", unit, as_of)
    return Datum(value, unit, Provenance(Source.MARKET_DATA, Verification.INDEPENDENTLY_VERIFIABLE, as_of), label)


def filing_datum(value: float | None, label: str, unit: Unit, as_of: date) -> Datum:
    """A figure from a regulatory filing — a company claim until cross-checked
    (§2.4). Verification stays company_claim_only by default."""
    if value is None:
        return missing(label, "not present in filing", unit, as_of)
    return Datum(value, unit, Provenance(Source.REGULATORY_FILING, Verification.COMPANY_CLAIM_ONLY, as_of), label)


def computed_datum(value: float | None, label: str, unit: Unit, as_of: date) -> Datum:
    """A figure ORVE computed deterministically from other data."""
    if value is None:
        return missing(label, "could not be computed from available inputs", unit, as_of)
    return Datum(value, unit, Provenance(Source.COMPUTED, Verification.INDEPENDENTLY_VERIFIABLE, as_of), label)


def third_party_datum(value: float | None, label: str, unit: Unit, as_of: date) -> Datum:
    """A figure from a third-party public aggregator (e.g. screener.in) that
    re-states company filings. Stays company_claim_only — re-stating a filing
    doesn't make it independently verified — until cross-checked against an
    independent source, at which point the caller may promote it (§4.7)."""
    if value is None:
        return missing(label, "not available from third-party source", unit, as_of, source=Source.THIRD_PARTY_PUBLIC)
    return Datum(value, unit, Provenance(Source.THIRD_PARTY_PUBLIC, Verification.COMPANY_CLAIM_ONLY, as_of), label)


def promote_to_verified(datum: Datum) -> Datum:
    """Return a copy of `datum` with verification upgraded to
    independently_verifiable — used only after a reconciliation check confirms
    it against an independent source. Never call this unconditionally."""
    if datum.is_missing:
        return datum
    return Datum(
        datum.value, datum.unit,
        Provenance(datum.provenance.source, Verification.INDEPENDENTLY_VERIFIABLE, datum.provenance.as_of),
        datum.label,
    )


def user_datum(value: float | None, label: str, unit: Unit, as_of: date, *, estimate: bool = False) -> Datum:
    """A figure the user entered (segment split, forward EPS). Tagged
    user_entered, or estimate if the user is forecasting (§4.11, §6.8)."""
    src = Source.ESTIMATE if estimate else Source.USER_ENTERED
    if value is None:
        return missing(label, "not entered by user", unit, as_of, source=src)
    return Datum(value, unit, Provenance(src, Verification.UNVERIFIABLE, as_of), label)
