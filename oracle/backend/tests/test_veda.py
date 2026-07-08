"""VEDA tests (§9): Sovrenn screen, engine, API endpoints."""

from app.db.models import (
    VedaCatalystEvent,
    VedaPortfolioHolding,
    VedaRankingSnapshot,
    VedaUniverseStock,
)
from app.db.session import get_session, init_db

init_db()
from app.veda.sovrenn_screen import SovrennScore, run_sovrenn_screen, sovrenn_verdict_label


def _analysis(**overrides) -> dict:
    """Build a fake ORACLE analysis result dict."""
    defaults = {
        "archetype": "SINGLE_BUSINESS",
        "company_name": "Test Co",
        "sector": "Technology",
        "is_financial_institution": False,
        "fundamentals": {"trailing_pe": 22, "pat": 1_000_000_000},
        "dcf": {"base": {"assumptions": {"fcf0": 500_000_000}}},
        "liquidity": {"reliable": True},
        "signals": [{"name": "RSI", "status": "green"}],
        "blended": {"margin_of_safety_flag": True, "margin_of_safety_pct": 45.0, "upside_pct_base": 30.0},
        "volatility_cone": {"annualized_volatility": 0.25},
    }
    defaults.update(overrides)
    return defaults


# ─── Sovrenn screen tests ────────────────────────────────────────────

def test_sovrenn_all_pass():
    r = run_sovrenn_screen(_analysis())
    assert isinstance(r, SovrennScore)
    assert r.passes >= 5
    assert r.verdict == "screen_passes"


def test_sovrenn_financial_not_applicable():
    r = run_sovrenn_screen(_analysis(is_financial_institution=True))
    assert r.total_applicable < 7  # simple business is n/a for financials


def test_sovrenn_no_fcf_no_pat():
    r = run_sovrenn_screen(_analysis(dcf={"base": {"assumptions": {"fcf0": None}}},
                                      fundamentals={"trailing_pe": 22, "pat": None}))
    assert any(c["result"] == "fail" for c in r.checks if "profit" in c["name"].lower())


def test_sovrenn_high_pe_fails():
    r = run_sovrenn_screen(_analysis(fundamentals={"trailing_pe": 55, "pat": 1_000_000_000}))
    pe_check = [c for c in r.checks if "PE" in c["name"]]
    assert len(pe_check) == 1
    assert pe_check[0]["result"] == "fail"


def test_sovrenn_no_pe_is_n_a():
    r = run_sovrenn_screen(_analysis(fundamentals={"trailing_pe": None, "pat": 1_000_000_000}))
    pe_check = [c for c in r.checks if "PE" in c["name"]]
    assert pe_check[0]["result"] == "n_a"


def test_sovrenn_futuristic_sector_passes():
    for s in ("Technology", "Healthcare", "Software", "Renewable Energy"):
        r = run_sovrenn_screen(_analysis(sector=s))
        sc = [c for c in r.checks if "Futuristic" in c["name"]]
        assert sc[0]["result"] == "pass", f"{s} should be futuristic"


def test_sovrenn_old_economy_fails():
    r = run_sovrenn_screen(_analysis(sector="Basic Materials"))
    sc = [c for c in r.checks if "Futuristic" in c["name"]]
    assert sc[0]["result"] == "fail"


def test_sovrenn_bearish_signals_fail():
    r = run_sovrenn_screen(_analysis(signals=[{"name": "RSI", "status": "red"},
                                               {"name": "MACD", "status": "red"}]))
    inst = [c for c in r.checks if "institutional" in c["name"].lower()]
    assert inst[0]["result"] == "fail"


def test_sovrenn_no_mos_fails():
    r = run_sovrenn_screen(_analysis(blended={"margin_of_safety_flag": False,
                                              "margin_of_safety_pct": 10.0,
                                              "upside_pct_base": 5.0}))
    mos = [c for c in r.checks if "MoS" in c["name"]]
    assert mos[0]["result"] == "fail"


def test_sovrenn_no_upside_fails():
    r = run_sovrenn_screen(_analysis(blended={"margin_of_safety_flag": True,
                                              "margin_of_safety_pct": 45.0,
                                              "upside_pct_base": -10.0}))
    cat = [c for c in r.checks if "catalyst" in c["name"].lower()]
    assert cat[0]["result"] == "fail"


def test_sovrenn_verdict_label():
    assert "Passes screen" in sovrenn_verdict_label("screen_passes")
    assert "Fails screen" in sovrenn_verdict_label("screen_fails")
    assert "Insufficient" in sovrenn_verdict_label("insufficient_data")
    assert sovrenn_verdict_label("unknown") == "unknown"


def test_sovrenn_empty_analysis():
    r = run_sovrenn_screen({})
    assert isinstance(r, SovrennScore)


def test_sovrenn_none_input():
    r = run_sovrenn_screen(None)
    assert r is None


# ─── DB model tests ──────────────────────────────────────────────────

_TEST_USER_ID = "test-user-fixture"


def test_universe_stock_create_and_query():
    from datetime import datetime, timezone
    session = get_session()
    try:
        s = VedaUniverseStock(user_id=_TEST_USER_ID, ticker="VEDATEST.NS",
                              company_name="VEDA Test Co",
                              sector="Technology", notes="test",
                              added_at=datetime.now(timezone.utc))
        session.add(s)
        session.commit()

        found = session.query(VedaUniverseStock).filter_by(
            user_id=_TEST_USER_ID, ticker="VEDATEST.NS"
        ).first()
        assert found is not None
        assert found.company_name == "VEDA Test Co"
        assert found.is_active == 1
    finally:
        session.query(VedaUniverseStock).filter_by(
            user_id=_TEST_USER_ID, ticker="VEDATEST.NS"
        ).delete()
        session.commit()
        session.close()


def test_universe_stock_soft_delete():
    from datetime import datetime, timezone
    session = get_session()
    try:
        s = VedaUniverseStock(user_id=_TEST_USER_ID, ticker="DELETEST.NS",
                              company_name="Delete Test",
                              added_at=datetime.now(timezone.utc))
        session.add(s)
        session.commit()

        s.is_active = 0
        session.commit()

        active = session.query(VedaUniverseStock).filter_by(
            user_id=_TEST_USER_ID, ticker="DELETEST.NS", is_active=1
        ).first()
        assert active is None
    finally:
        session.query(VedaUniverseStock).filter_by(
            user_id=_TEST_USER_ID, ticker="DELETEST.NS"
        ).delete()
        session.commit()
        session.close()


def test_ranking_snapshot_save():
    from datetime import datetime, timezone
    session = get_session()
    try:
        snap = VedaRankingSnapshot(
            run_id="test_run_001", ticker="SNAP.NS", company_name="Snapshot Co",
            sector="Technology", current_price=100.0, fair_value_base=120.0,
            upside_pct=20.0, margin_of_safety_pct=16.7, mos_flag=1,
            archetype="SINGLE_BUSINESS", annualized_vol=0.25,
            signal_score="bullish", liquidity_reliable=1,
            analyzed_at=datetime.now(timezone.utc),
        )
        session.add(snap)
        session.commit()

        found = session.query(VedaRankingSnapshot).filter_by(run_id="test_run_001").first()
        assert found is not None
        assert found.ticker == "SNAP.NS"
        assert found.upside_pct == 20.0
        assert found.mos_flag == 1
    finally:
        session.query(VedaRankingSnapshot).filter_by(run_id="test_run_001").delete()
        session.commit()
        session.close()


def test_ranking_snapshot_error_stock():
    from datetime import datetime, timezone
    session = get_session()
    try:
        snap = VedaRankingSnapshot(
            run_id="test_run_err", ticker="BROKEN.NS", error="Failed: no data",
            analyzed_at=datetime.now(timezone.utc),
        )
        session.add(snap)
        session.commit()

        found = session.query(VedaRankingSnapshot).filter_by(run_id="test_run_err").first()
        assert found.is_error is True
        assert "no data" in found.error
    finally:
        session.query(VedaRankingSnapshot).filter_by(run_id="test_run_err").delete()
        session.commit()
        session.close()


def test_catalyst_event_create():
    from datetime import datetime, timezone
    session = get_session()
    try:
        c = VedaCatalystEvent(
            ticker="CAT.NS", event_type="earnings", headline="Q1 beat",
            event_date="2026-06-15", materiality="high",
            created_at=datetime.now(timezone.utc),
        )
        session.add(c)
        session.commit()

        found = session.query(VedaCatalystEvent).filter_by(ticker="CAT.NS").first()
        assert found is not None
        assert found.headline == "Q1 beat"
        assert found.materiality == "high"
    finally:
        session.query(VedaCatalystEvent).filter_by(ticker="CAT.NS").delete()
        session.commit()
        session.close()


def test_portfolio_holding_create_and_update():
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    session = get_session()
    try:
        h = VedaPortfolioHolding(user_id="default", ticker="HOLD.NS", shares=100,
                                 avg_cost_per_share=500.0, added_at=now, updated_at=now)
        session.add(h)
        session.commit()

        found = session.get(VedaPortfolioHolding, ("default", "HOLD.NS"))
        assert found is not None
        assert found.shares == 100
        assert found.avg_cost_per_share == 500.0

        found.shares = 150
        session.commit()

        updated = session.get(VedaPortfolioHolding, ("default", "HOLD.NS"))
        assert updated.shares == 150
    finally:
        session.query(VedaPortfolioHolding).filter_by(ticker="HOLD.NS").delete()
        session.commit()
        session.close()


# ─── API endpoint tests ──────────────────────────────────────────────

def test_veda_universe_empty():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    session = get_session()
    try:
        session.query(VedaUniverseStock).delete()
        session.query(VedaRankingSnapshot).delete()
        session.commit()
    finally:
        session.close()

    r = client.get("/api/veda/universe")
    assert r.status_code == 200
    assert r.json()["stocks"] == []


def test_veda_add_and_list_universe():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    r = client.post("/api/veda/universe", params={"ticker": "VEDAAPITEST1.NS", "company_name": "VEDA API Test", "sector": "Technology"})
    assert r.status_code == 200
    assert r.json()["status"] == "added"

    r = client.get("/api/veda/universe")
    tickers = [s["ticker"] for s in r.json()["stocks"]]
    assert "VEDAAPITEST1.NS" in tickers

    session = get_session()
    try:
        session.query(VedaUniverseStock).filter_by(ticker="VEDAAPITEST1.NS").delete()
        session.commit()
    finally:
        session.close()


def test_veda_remove_from_universe():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    client.post("/api/veda/universe", params={"ticker": "VEDAAPITEST2.NS"})
    r = client.delete("/api/veda/universe/VEDAAPITEST2.NS")
    assert r.status_code == 200
    assert r.json()["status"] == "removed"

    r = client.get("/api/veda/universe")
    assert all(s["ticker"] != "VEDAAPITEST2.NS" for s in r.json()["stocks"])

    session = get_session()
    try:
        session.query(VedaUniverseStock).filter_by(ticker="VEDAAPITEST2.NS").delete()
        session.commit()
    finally:
        session.close()


def test_veda_crud_catalyst():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    r = client.post("/api/veda/catalysts", params={
        "ticker": "CATAPITEST.NS", "event_type": "buyback",
        "headline": "₹500 Cr buyback approved",
        "materiality": "high",
    })
    assert r.status_code == 200
    catalyst_id = r.json()["id"]

    r = client.get("/api/veda/catalysts", params={"ticker": "CATAPITEST.NS"})
    catalysts = r.json()["catalysts"]
    assert len(catalysts) == 1
    assert catalysts[0]["headline"] == "₹500 Cr buyback approved"
    assert catalysts[0]["materiality"] == "high"

    session = get_session()
    try:
        session.query(VedaCatalystEvent).filter_by(ticker="CATAPITEST.NS").delete()
        session.commit()
    finally:
        session.close()


def test_veda_portfolio_add_remove():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    r = client.post("/api/veda/portfolio/holdings", params={
        "ticker": "PORTAPITEST.NS", "shares": 50, "avg_cost_per_share": 1000.0,
    })
    assert r.status_code == 200
    assert r.json()["status"] == "saved"

    r = client.delete("/api/veda/portfolio/holdings/PORTAPITEST.NS")
    assert r.status_code == 200

    r = client.get("/api/veda/portfolio")
    assert all(h["ticker"] != "PORTAPITEST.NS" for h in r.json()["holdings"])


def test_veda_ranking_and_sectors_empty():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    r = client.get("/api/veda/ranking")
    assert r.status_code == 200
    assert "stocks" in r.json()

    r = client.get("/api/veda/ranking/sectors")
    assert r.status_code == 200
    assert "sectors" in r.json()


def test_veda_batch_analyze_empty_universe_returns_400():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    session = get_session()
    try:
        session.query(VedaUniverseStock).delete()
        session.query(VedaRankingSnapshot).delete()
        session.commit()
    finally:
        session.close()

    r = client.post("/api/veda/analyze")
    assert r.status_code == 400


def test_veda_remove_nonexistent_holding():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    r = client.delete("/api/veda/portfolio/holdings/NOSUCHTICKER.NS")
    assert r.status_code == 200


def test_veda_add_duplicate_universe_is_idempotent():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    client.post("/api/veda/universe", params={"ticker": "DUPE.NS"})
    r2 = client.post("/api/veda/universe", params={"ticker": "DUPE.NS", "notes": "updated"})
    assert r2.status_code == 200
    assert r2.json()["status"] == "added"

    session = get_session()
    try:
        session.query(VedaUniverseStock).filter_by(ticker="DUPE.NS").delete()
        session.commit()
    finally:
        session.close()
