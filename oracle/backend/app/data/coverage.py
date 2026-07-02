"""Coverage + staleness scoring (ORVE roadmap Phase 3 §2.3 / §4.10).

A thinly-covered stock should visibly look thin: "N of M fields populated; K
stale." This is separate from the reconciliation-driven confidence score
(canonical.confidence_score) — coverage is about *how much* data exists and
*how fresh* it is, not whether it ties out internally. Both are shown.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.data.dataset import CompanyDataset

TRACKED_FIELDS: tuple[str, ...] = (
    "revenue", "ebitda", "ebit", "pat", "depreciation_amortisation", "capex", "fcf",
    "borrowings_ex_leases", "lease_liabilities", "cash", "current_investments",
    "equity_book_value", "trailing_eps", "book_value_per_share", "dividend_per_share",
    "return_on_equity",
)

# How old an as_of date can be before a populated field counts as stale.
# Financial-statement lines are quarterly/annual by nature; price is daily.
STALE_AFTER_DAYS: dict[str, int] = {
    "trailing_eps": 7, "book_value_per_share": 7, "dividend_per_share": 7, "return_on_equity": 7,
}
DEFAULT_STALE_AFTER_DAYS = 120  # statement lines: stale once well past a quarter old


@dataclass(frozen=True)
class CoverageReport:
    populated: int
    total: int
    missing_fields: list[str]
    stale_fields: list[str]

    @property
    def pct(self) -> float:
        return (self.populated / self.total * 100) if self.total else 0.0

    def to_dict(self) -> dict:
        return {
            "populated": self.populated,
            "total": self.total,
            "pct": round(self.pct, 1),
            "missing_fields": self.missing_fields,
            "stale_fields": self.stale_fields,
            "summary": f"{self.populated} of {self.total} fields populated; "
                       f"{len(self.missing_fields)} missing, {len(self.stale_fields)} stale",
        }


def coverage_report(ds: CompanyDataset, today: date | None = None) -> CoverageReport:
    today = today or date.today()
    missing: list[str] = []
    stale: list[str] = []
    populated = 0

    for field in TRACKED_FIELDS:
        datum = getattr(ds, field)
        if datum.is_missing:
            missing.append(field)
            continue
        populated += 1
        threshold = STALE_AFTER_DAYS.get(field, DEFAULT_STALE_AFTER_DAYS)
        age_days = (today - datum.provenance.as_of).days
        if age_days > threshold:
            stale.append(field)

    return CoverageReport(populated=populated, total=len(TRACKED_FIELDS), missing_fields=missing, stale_fields=stale)
