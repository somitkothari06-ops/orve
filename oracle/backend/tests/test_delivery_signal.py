"""Tests for delivery-signal intelligence — the conviction-vs-froth read that
uses our own delivery data. Pure-function tests over synthetic price/delivery."""

from app.intelligence.delivery import compute_delivery_signal


def _rows(closes, delivs):
    """Build [(date, close, delivery_pct)] ascending. Equal lengths."""
    return [(f"2026-01-{i+1:02d}", c, d) for i, (c, d) in enumerate(zip(closes, delivs))]


def _series(n, close_fn, deliv):
    return _rows([close_fn(i) for i in range(n)], [deliv] * n)


def test_accumulation_price_up_delivery_elevated():
    # 60 baseline days at 30% delivery flat price, then 20 recent days rising +10% at 55% delivery
    base = _series(45, lambda i: 100.0, 30.0)
    recent = _rows([100 + i * 0.6 for i in range(20)], [55.0] * 20)
    sig = compute_delivery_signal(base + recent)
    assert sig.signal == "ACCUMULATION" and sig.tone == "green"
    assert sig.price_trend_pct > 3 and sig.recent_delivery_pct > sig.baseline_delivery_pct


def test_distribution_price_down_delivery_elevated():
    base = _series(45, lambda i: 100.0, 30.0)
    recent = _rows([100 - i * 0.6 for i in range(20)], [55.0] * 20)
    sig = compute_delivery_signal(base + recent)
    assert sig.signal == "DISTRIBUTION" and sig.tone == "red"


def test_speculative_price_up_delivery_suppressed():
    base = _series(45, lambda i: 100.0, 50.0)
    recent = _rows([100 + i * 0.6 for i in range(20)], [25.0] * 20)  # delivery collapses
    sig = compute_delivery_signal(base + recent)
    assert sig.signal == "SPECULATIVE" and sig.tone == "warn"


def test_quiet_when_delivery_and_price_normal():
    rows = _series(65, lambda i: 100.0, 40.0)
    sig = compute_delivery_signal(rows)
    assert sig.signal == "QUIET"


def test_active_interest_elevated_but_flat_price():
    base = _series(45, lambda i: 100.0, 30.0)
    recent = _rows([100.0] * 20, [55.0] * 20)  # high delivery, flat price
    sig = compute_delivery_signal(base + recent)
    assert sig.signal == "ACTIVE_INTEREST"


def test_insufficient_history():
    sig = compute_delivery_signal(_series(10, lambda i: 100.0, 40.0))
    assert sig.signal == "INSUFFICIENT"


def test_insufficient_when_delivery_all_null():
    rows = _rows([100.0 + i for i in range(65)], [None] * 65)
    sig = compute_delivery_signal(rows)
    assert sig.signal == "INSUFFICIENT"  # prices but no delivery -> can't read


def test_spike_flagged():
    base = _series(45, lambda i: 100.0, 30.0)
    recent = _rows([100 + i * 0.6 for i in range(19)] + [111.4], [55.0] * 19 + [95.0])
    sig = compute_delivery_signal(base + recent)
    assert sig.spike is True and "spike" in sig.detail.lower()


def test_descriptive_not_advice():
    """SEBI-safe: no buy/sell directive language in the output."""
    base = _series(45, lambda i: 100.0, 30.0)
    recent = _rows([100 + i * 0.6 for i in range(20)], [55.0] * 20)
    text = (compute_delivery_signal(base + recent).headline + " " +
            compute_delivery_signal(base + recent).detail).lower()
    for banned in ("buy now", "sell now", "you should buy", "you should sell"):
        assert banned not in text
