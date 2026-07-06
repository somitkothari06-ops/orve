"""Router + applicability-gate tests (§3.1–3.2 / §6.7)."""

from app.valuation.router import Archetype, classify, route


def test_bank_routes_to_pb_not_dcf():
    d = route(sector="Financial Services", industry="Banks - Regional", is_loss_maker=False)
    assert d.archetype == Archetype.BANK
    assert d.primary_method == "pb_roe"
    assert d.gates["dcf"]["enabled"] is False
    assert d.gates["ev_ebitda"]["enabled"] is False
    assert d.gates["pb_roe"]["enabled"] is True


def test_nbfc_routes_to_pb_not_loss_maker_sotp():
    # Tata Capital's real yfinance sector/industry: an NBFC, not a literal
    # "bank", but EV/DCF are equally meaningless for a lender (§6.1 — "Bank /
    # financial" covers financial institutions broadly).
    d = route(sector="Financial Services", industry="Credit Services", is_loss_maker=True)
    assert d.archetype == Archetype.BANK
    assert d.primary_method == "pb_roe"
    assert d.gates["dcf"]["enabled"] is False
    assert d.gates["ev_ebitda"]["enabled"] is False


def test_insurance_and_asset_management_route_to_bank_archetype():
    for industry in ("Insurance - Life", "Asset Management", "Mortgage Finance"):
        d = route(sector="Financial Services", industry=industry, is_loss_maker=False)
        assert d.archetype == Archetype.BANK, f"{industry} should route to BANK archetype"


def test_non_financial_loss_maker_still_routes_to_loss_maker():
    d = route(sector="Consumer Cyclical", industry="Internet Retail", is_loss_maker=True)
    assert d.archetype == Archetype.LOSS_MAKER


def test_loss_maker_disables_dcf_and_pe():
    d = route(sector="Consumer Cyclical", industry="Internet Retail", is_loss_maker=True)
    assert d.archetype == Archetype.LOSS_MAKER
    assert d.gates["dcf"]["enabled"] is False
    assert "free cash flow" in d.gates["dcf"]["reason"]
    assert d.gates["peer_pe"]["enabled"] is False
    assert d.primary_method == "sotp"


def test_it_services_routes_to_franchise():
    # IT Services companies (INFY, TCS, Wipro class) are valued on peer P/E as
    # primary — mature sector, deep comparables, market prices on earnings multiples.
    # Archetype was changed from SINGLE_BUSINESS → FRANCHISE; this test documents
    # the current intended behaviour.
    d = route(sector="Technology", industry="Information Technology Services", is_loss_maker=False)
    assert d.archetype == Archetype.FRANCHISE
    assert d.primary_method == "peer_pe"
    assert d.gates["peer_pe"]["enabled"] is True


def test_infra_routes_to_ev_ebitda_reverse_dcf():
    d = route(sector="Utilities", industry="Utilities - Renewable", is_loss_maker=False)
    assert d.archetype == Archetype.ANNUITY_INFRA
    assert d.primary_method == "ev_ebitda"
    assert d.cross_check_method == "reverse_dcf"


def test_multi_segment_when_user_defines_segments():
    d = route(sector="Energy", industry="Oil & Gas Refining", is_loss_maker=False, n_segments=3)
    assert d.archetype == Archetype.MULTI_SEGMENT
    assert d.primary_method == "sotp"


def test_user_override_wins():
    d = route(sector="Technology", industry="Software", is_loss_maker=False, override=Archetype.FRANCHISE)
    assert d.archetype == Archetype.FRANCHISE
    assert d.primary_method == "peer_pe"
    assert "overridden" in d.archetype_reason


def test_bank_classified_before_loss_maker():
    # a loss-making bank is still a bank (valued on P/B), not a generic loss-maker
    arch, _ = classify("Financial Services", "Banks - Regional", is_loss_maker=True)
    assert arch == Archetype.BANK
