"""Coverage/confidence score tests (Phase 3 §2.3): thinly-covered names must
visibly look thin; staleness is based on each field's own as_of date."""

from datetime import date, timedelta

from app.data.contract import Source, Unit, Verification, computed_datum, filing_datum, missing
from app.data.coverage import TRACKED_FIELDS, coverage_report


class _FakeShares:
    diluted_weighted = 100.0
    basic = 100.0


class _FakeDataset:
    """Minimal stand-in exposing only the attributes coverage_report reads."""

    def __init__(self, today: date, populate: dict[str, float] | None = None, ages: dict[str, int] | None = None):
        populate = populate or {}
        ages = ages or {}
        for field in TRACKED_FIELDS:
            as_of = today - timedelta(days=ages.get(field, 0))
            value = populate.get(field)
            setattr(self, field, filing_datum(value, field, Unit.INR, as_of) if value is not None else missing(field, "not present", Unit.INR, today))


def test_fully_populated_fresh_dataset_has_full_coverage():
    today = date(2026, 6, 28)
    ds = _FakeDataset(today, populate={f: 100.0 for f in TRACKED_FIELDS})
    report = coverage_report(ds, today=today)
    assert report.populated == len(TRACKED_FIELDS)
    assert report.missing_fields == []
    assert report.stale_fields == []
    assert report.pct == 100.0


def test_missing_fields_are_counted_not_zeroed():
    today = date(2026, 6, 28)
    ds = _FakeDataset(today, populate={"revenue": 100.0})  # everything else missing
    report = coverage_report(ds, today=today)
    assert report.populated == 1
    assert len(report.missing_fields) == len(TRACKED_FIELDS) - 1
    assert "ebitda" in report.missing_fields


def test_old_data_is_flagged_stale():
    today = date(2026, 6, 28)
    ds = _FakeDataset(today, populate={"revenue": 100.0}, ages={"revenue": 400})  # over a year old
    report = coverage_report(ds, today=today)
    assert "revenue" in report.stale_fields
    assert report.populated == 1  # still counted as populated, just stale


def test_recent_data_is_not_stale():
    today = date(2026, 6, 28)
    ds = _FakeDataset(today, populate={"revenue": 100.0}, ages={"revenue": 30})
    report = coverage_report(ds, today=today)
    assert "revenue" not in report.stale_fields


def test_per_share_fields_have_tighter_staleness_window():
    today = date(2026, 6, 28)
    # trailing_eps is market-derived and should go stale much faster than a
    # statement line at the same age
    ds = _FakeDataset(today, populate={"trailing_eps": 50.0}, ages={"trailing_eps": 30})
    report = coverage_report(ds, today=today)
    assert "trailing_eps" in report.stale_fields


def test_summary_string_reports_all_three_numbers():
    today = date(2026, 6, 28)
    ds = _FakeDataset(today, populate={"revenue": 100.0}, ages={"revenue": 400})
    report = coverage_report(ds, today=today)
    d = report.to_dict()
    assert "1 of" in d["summary"]
    assert "missing" in d["summary"] and "stale" in d["summary"]
