"""Corporate-actions parser tests (Spec 3 Phase 2.4). Real-world NSE purpose
strings -> typed actions, with the paranoid rule that ambiguous splits become
UNKNOWN (raw kept) rather than being guessed."""

import sqlite3

from app.data import store
from app.data.adjust import action_factor
from app.data.ingest.corp_actions import parse_purpose, upsert_actions


def test_bonus():
    a = parse_purpose("Bonus 1:1")
    assert a.action_type == "BONUS" and a.ratio_num == 1 and a.ratio_den == 1
    assert action_factor(a.action_type, a.ratio_num, a.ratio_den) == 2.0


def test_bonus_with_words():
    a = parse_purpose("Bonus issue of equity shares 3 : 5")
    assert a.action_type == "BONUS" and a.ratio_num == 3 and a.ratio_den == 5


def test_face_value_split():
    a = parse_purpose("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share")
    assert a.action_type == "SPLIT" and a.ratio_num == 10 and a.ratio_den == 2
    assert action_factor(a.action_type, a.ratio_num, a.ratio_den) == 5.0


def test_face_value_split_alt_wording():
    a = parse_purpose("Sub-Division of Shares from Rs 5 to Rs 1")
    assert a.action_type == "SPLIT" and a.ratio_num == 5 and a.ratio_den == 1


def test_rights_stored_not_adjusted():
    a = parse_purpose("Rights 3:8 @ Premium Rs 100")
    assert a.action_type == "RIGHTS" and a.ratio_num == 3 and a.ratio_den == 8
    # rights must NOT move the adjusted price
    assert action_factor(a.action_type, a.ratio_num, a.ratio_den) == 1.0


def test_dividend_amount():
    a = parse_purpose("Dividend - Rs 6 Per Share")
    assert a.action_type == "DIVIDEND" and a.amount == 6.0


def test_ambiguous_split_ratio_goes_unknown():
    # bare "split 1:5" — direction ambiguous in Indian filings -> UNKNOWN, raw kept
    a = parse_purpose("Stock Split 1:5")
    assert a.action_type == "UNKNOWN"
    assert a.raw_text == "Stock Split 1:5"


def test_garbage_goes_unknown_with_raw():
    a = parse_purpose("Scheme of Arrangement / Amalgamation")
    assert a.action_type == "UNKNOWN"
    assert "Amalgamation" in a.raw_text


def test_empty_is_unknown():
    assert parse_purpose("").action_type == "UNKNOWN"
    assert parse_purpose(None).action_type == "UNKNOWN"


def test_upsert_is_idempotent_and_counts():
    conn = sqlite3.connect(":memory:")
    store.ensure_schema(conn)
    records = [
        ("INE001", "2025-03-10", "Bonus 1:1"),
        ("INE001", "2025-06-01", "Face Value Split From Rs 10 to Rs 2"),
        ("INE002", "2025-04-01", "Dividend - Rs 5 Per Share"),
        ("INE003", "2025-05-01", "Scheme of Arrangement"),
    ]
    counts = upsert_actions(records, conn)
    assert counts == {"BONUS": 1, "SPLIT": 1, "DIVIDEND": 1, "UNKNOWN": 1}
    upsert_actions(records, conn)  # re-run: no duplicates
    n = conn.execute("SELECT COUNT(*) FROM corporate_actions").fetchone()[0]
    assert n == 4
    # UNKNOWN row keeps its raw text
    raw = conn.execute(
        "SELECT raw_text FROM corporate_actions WHERE action_type='UNKNOWN'").fetchone()[0]
    assert "Arrangement" in raw


# ── NSE JSON parsing (network layer) ──────────────────────────────────────────

from datetime import date
from app.data.ingest.corp_actions import parse_actions_json, _iso_ex_date, ingest_range


def test_iso_ex_date_formats():
    assert _iso_ex_date("05-Jun-2026") == "2026-06-05"
    assert _iso_ex_date("2026-06-05") == "2026-06-05"
    assert _iso_ex_date("garbage") is None


def test_parse_actions_json_uses_isin_or_resolves_symbol():
    data = [
        {"symbol": "INFY", "isin": "INE009A01021", "subject": "Bonus 1:1", "exDate": "10-Mar-2025"},
        {"symbol": "ACME", "subject": "Face Value Split From Rs 10 to Rs 2", "exDate": "01-Jun-2025"},  # no isin -> resolve
        {"symbol": "UNKNOWN", "subject": "Dividend Rs 5", "exDate": "01-Jul-2025"},  # unresolvable -> skipped
        {"symbol": "X", "subject": "", "exDate": "01-Jul-2025"},  # no subject -> skipped
    ]
    resolve = {"ACME": "INE_ACME"}.get
    out = parse_actions_json(data, resolve)
    assert ("INE009A01021", "2025-03-10", "Bonus 1:1") in out
    assert ("INE_ACME", "2025-06-01", "Face Value Split From Rs 10 to Rs 2") in out
    assert len(out) == 2  # UNKNOWN + empty-subject dropped


def test_ingest_range_end_to_end(monkeypatch):
    import sqlite3
    from app.data import store
    from app.data.ingest import corp_actions as ca
    conn = sqlite3.connect(":memory:")
    store.ensure_schema(conn)
    monkeypatch.setattr(ca, "download_corp_actions",
                        lambda f, t, session=None: [
                            {"isin": "INE009A01021", "subject": "Bonus 1:1", "exDate": "10-Mar-2025"}])
    counts = ca.ingest_range(date(2025, 1, 1), date(2025, 12, 31), conn=conn, resolve_isin=lambda s: None)
    assert counts.get("BONUS") == 1
    row = conn.execute("SELECT action_type, ratio_num, ratio_den FROM corporate_actions").fetchone()
    assert row == ("BONUS", 1.0, 1.0)
