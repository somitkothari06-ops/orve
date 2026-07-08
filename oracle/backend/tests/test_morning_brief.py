"""Tests for the morning-brief aggregator — materiality ranking, per-ticker
de-duplication, capping, and narration."""

from app.intelligence.morning_brief import assemble_brief, _MATERIALITY


def test_empty_brief():
    b = assemble_brief([])
    assert b.count == 0
    assert "Nothing material" in b.headline


def test_single_item_headline():
    b = assemble_brief([{"type": "buy_range", "ticker": "X.NS", "detail": "crossed in"}])
    assert b.count == 1
    assert "1 thing changed" in b.headline
    assert b.items[0]["tone"] == "green"


def test_ranked_by_materiality():
    changes = [
        {"type": "review_due", "ticker": "A.NS", "detail": "old"},
        {"type": "buy_range", "ticker": "B.NS", "detail": "cross"},
        {"type": "delivery_spike", "ticker": "C.NS", "detail": "spike"},
    ]
    b = assemble_brief(changes)
    # buy_range (100) > delivery_spike (50) > review_due (30)
    assert [i["ticker"] for i in b.items] == ["B.NS", "C.NS", "A.NS"]


def test_dedupes_to_most_material_per_ticker():
    # Same ticker with two changes -> only the more material one survives.
    changes = [
        {"type": "delivery_spike", "ticker": "X.NS", "detail": "spike"},
        {"type": "thesis_weakened", "ticker": "X.NS", "detail": "downgrade"},
    ]
    b = assemble_brief(changes)
    assert b.count == 1
    assert b.items[0]["type"] == "thesis_weakened"  # 90 > 50


def test_caps_at_max_items():
    changes = [{"type": "buy_range", "ticker": f"T{i}.NS", "detail": "x"} for i in range(10)]
    b = assemble_brief(changes, max_items=3)
    assert b.count == 3
    assert "3 things changed" in b.headline


def test_unknown_type_ignored():
    b = assemble_brief([{"type": "nonsense", "ticker": "X.NS"}])
    assert b.count == 0


def test_missing_ticker_ignored():
    b = assemble_brief([{"type": "buy_range", "detail": "no ticker"}])
    assert b.count == 0


def test_tone_mapping():
    b = assemble_brief([
        {"type": "thesis_weakened", "ticker": "A.NS"},
        {"type": "accumulation", "ticker": "B.NS"},
        {"type": "review_due", "ticker": "C.NS"},
    ])
    tones = {i["ticker"]: i["tone"] for i in b.items}
    assert tones["A.NS"] == "red" and tones["B.NS"] == "green" and tones["C.NS"] == "neutral"


def test_materiality_ordering_is_sane():
    # buy_range is the most material, review_due the least.
    assert _MATERIALITY["buy_range"] == max(_MATERIALITY.values())
    assert _MATERIALITY["review_due"] == min(_MATERIALITY.values())
