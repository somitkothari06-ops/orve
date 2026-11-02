"""API smoke tests for the ORVE Engine endpoints (Top Picks, crisis simulator,
you-vs-model scorecard). Import app.db.session before app.main (see
test_user_isolation for why)."""

from app.db.session import get_session, init_db
from app.db.models import DecisionLog, OrveScoreSnapshot

init_db()


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def test_top_picks_serves_from_snapshots():
    client = _client()
    s = get_session()
    try:
        s.query(OrveScoreSnapshot).filter(OrveScoreSnapshot.ticker.like("TP%")).delete(synchronize_session=False)
        s.add(OrveScoreSnapshot(ticker="TP1.NS", snapshot_date="2026-07-01", orve_score=88,
                                verdict="BUY", price_at_snapshot=100, company_name="TP1"))
        s.add(OrveScoreSnapshot(ticker="TP2.NS", snapshot_date="2026-07-01", orve_score=72,
                                verdict="WATCH", price_at_snapshot=50, company_name="TP2"))
        s.commit()
    finally:
        s.close()

    r = client.get("/api/veda/top-picks", params={"limit": 10})
    assert r.status_code == 200
    body = r.json()
    tickers = [p["ticker"] for p in body["picks"]]
    assert "TP1.NS" in tickers and "TP2.NS" in tickers
    # higher score ranks first
    i1, i2 = tickers.index("TP1.NS"), tickers.index("TP2.NS")
    assert i1 < i2

    s = get_session()
    try:
        s.query(OrveScoreSnapshot).filter(OrveScoreSnapshot.ticker.like("TP%")).delete(synchronize_session=False)
        s.commit()
    finally:
        s.close()


def test_crisis_list_and_empty_portfolio():
    client = _client()
    crises = client.get("/api/veda/crisis").json()["crises"]
    assert {c["key"] for c in crises} == {"covid", "rate_hike_2022", "nbfc_2018"}

    # A user with no holdings gets an unavailable (not an error).
    r = client.get("/api/veda/crisis/covid", headers={"Authorization": "Bearer nobody-crisis"})
    assert r.status_code == 200
    assert r.json()["available"] is False


def test_morning_brief_endpoint():
    client = _client()
    # A user with nothing tracked -> a well-formed, empty brief (not an error).
    body = client.get("/api/morning-brief", headers={"Authorization": "Bearer brief-empty-user"}).json()
    assert body["count"] == 0
    assert "headline" in body and isinstance(body["items"], list)


def test_scorecard_endpoint_shape():
    client = _client()
    uid = "scorecard-user"
    s = get_session()
    try:
        s.query(DecisionLog).filter_by(user_id=uid).delete(synchronize_session=False)
        s.query(OrveScoreSnapshot).filter(OrveScoreSnapshot.ticker == "SCARD.NS").delete(synchronize_session=False)
        # user bought what the model said AVOID at 100
        s.add(DecisionLog(user_id=uid, ticker="SCARD.NS", action="BUY", verdict="AVOID",
                          price_at_decision=100, quantity=10))
        # latest price 130 -> user was right
        s.add(OrveScoreSnapshot(ticker="SCARD.NS", snapshot_date="2026-07-01", orve_score=40,
                                verdict="AVOID", price_at_snapshot=130))
        s.commit()
    finally:
        s.close()

    body = client.get("/api/journal/scorecard", headers={"Authorization": f"Bearer {uid}"}).json()
    assert body["overrides"] == 1
    assert body["overrides_user_right"] == 1
    assert body["net_override_rupees"] == 300.0

    s = get_session()
    try:
        s.query(DecisionLog).filter_by(user_id=uid).delete(synchronize_session=False)
        s.query(OrveScoreSnapshot).filter(OrveScoreSnapshot.ticker == "SCARD.NS").delete(synchronize_session=False)
        s.commit()
    finally:
        s.close()
