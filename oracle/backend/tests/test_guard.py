"""The number-guard must pass clean narratives and catch invented numbers."""

from app.narrative.guard import verify_narrative_numbers

INPUTS = {
    "current_price": "INR 1,041.20",
    "fair_value_base": "INR 1,459",
    "upside_pct": "40.1%",
    "trailing_pe": "13.70",
    "price_to_book": "4.55",
}


def test_clean_narrative_passes():
    text = (
        "Infosys trades at INR 1,041.20, below our fair value of INR 1,459 "
        "(40.1% upside). Its P/E is 13.70 and price-to-book is 4.55."
    )
    result = verify_narrative_numbers(text, INPUTS)
    assert result.ok
    assert result.unverified == []


def test_invented_number_is_flagged():
    text = "Infosys is worth INR 1,459, but revenue grew 27.3% last year."
    result = verify_narrative_numbers(text, INPUTS)
    assert not result.ok
    assert "27.3" in result.unverified


def test_years_and_small_counts_are_ignored():
    text = "Founded in 1981, Infosys has 4 main risks and trades at INR 1,041.20."
    result = verify_narrative_numbers(text, INPUTS)
    # 1981 (year) and 4 (small count) must not be flagged; the price matches.
    assert result.ok


def test_tolerance_allows_rounding():
    text = "The price-to-book is about 4.55 and the stock sits near INR 1,459."
    result = verify_narrative_numbers(text, INPUTS)
    assert result.ok
