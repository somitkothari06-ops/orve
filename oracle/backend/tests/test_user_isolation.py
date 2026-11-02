"""BUG-030: prove per-user isolation of price alerts, paper portfolio, and the
decision journal. Two users must never see or mutate each other's rows.

NOTE: import app.db.session BEFORE app.main anywhere (app.main's load_dotenv
sets a Postgres DATABASE_URL; importing session first binds the SQLite test
engine). app.main / TestClient are therefore imported inside each test.
"""

from app.db.session import get_session, init_db
from app.db.models import PriceAlert, VedaPortfolioHolding, DecisionLog

init_db()

UA = "iso-user-A"
UB = "iso-user-B"


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def _cleanup():
    s = get_session()
    try:
        s.query(PriceAlert).filter(PriceAlert.user_id.in_([UA, UB])).delete(synchronize_session=False)
        s.query(DecisionLog).filter(DecisionLog.user_id.in_([UA, UB])).delete(synchronize_session=False)
        s.query(VedaPortfolioHolding).filter(VedaPortfolioHolding.user_id.in_([UA, UB])).delete(synchronize_session=False)
        s.commit()
    finally:
        s.close()


def test_price_alerts_isolated_between_users():
    client = _client()
    _cleanup()
    try:
        client.post("/api/alerts", json={"ticker": "ISOA.NS",
                                         "target_price": 100, "direction": "above"},
                    headers={"Authorization": f"Bearer {UA}"})
        a_list = client.get("/api/alerts", headers={"Authorization": f"Bearer {UA}"}).json()
        b_list = client.get("/api/alerts", headers={"Authorization": f"Bearer {UB}"}).json()
        assert any(x["ticker"] == "ISOA.NS" for x in a_list)
        assert all(x["ticker"] != "ISOA.NS" for x in b_list)  # B can't see A's alert

        # B cannot delete A's alert
        alert_id = a_list[0]["id"]
        assert client.delete(f"/api/alerts/{alert_id}", headers={"Authorization": f"Bearer {UB}"}).status_code == 404
        assert client.delete(f"/api/alerts/{alert_id}", headers={"Authorization": f"Bearer {UA}"}).status_code == 200
    finally:
        _cleanup()


def test_portfolio_isolated_between_users():
    client = _client()
    _cleanup()
    try:
        client.post("/api/veda/portfolio/holdings",
                    params={"ticker": "ISOB.NS", "shares": 10},
                    headers={"Authorization": f"Bearer {UA}"})
        a = client.get("/api/veda/portfolio", headers={"Authorization": f"Bearer {UA}"}).json()
        b = client.get("/api/veda/portfolio", headers={"Authorization": f"Bearer {UB}"}).json()
        assert any(h["ticker"] == "ISOB.NS" for h in a["holdings"])
        assert all(h["ticker"] != "ISOB.NS" for h in b["holdings"])
    finally:
        _cleanup()


def test_journal_isolated_between_users():
    client = _client()
    _cleanup()
    try:
        client.post("/api/journal", json={"ticker": "ISOC.NS", "action": "BUY"},
                    headers={"Authorization": f"Bearer {UA}"})
        a = client.get("/api/journal", headers={"Authorization": f"Bearer {UA}"}).json()
        b = client.get("/api/journal", headers={"Authorization": f"Bearer {UB}"}).json()
        assert any(d["ticker"] == "ISOC.NS" for d in a["decisions"])
        assert all(d["ticker"] != "ISOC.NS" for d in b["decisions"])
    finally:
        _cleanup()
