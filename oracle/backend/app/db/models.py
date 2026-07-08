from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, PrimaryKeyConstraint, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class StockSnapshot(Base):
    """One row per fetch — a record of what we computed and when, so the
    user can look back at prior analyses. Not used for any automated
    learning loop in Phase 1."""

    __tablename__ = "stock_snapshot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    financial_fields: Mapped[dict] = mapped_column(JSON, nullable=False)
    indicators: Mapped[dict] = mapped_column(JSON, nullable=False)
    valuation: Mapped[dict] = mapped_column(JSON, nullable=False)


class CompanyFinancials(Base):
    """Canonical, typed snapshot of a company's figures (ORVE roadmap §4).

    Money columns are INR absolute rupees; per-share columns are INR per share.
    A NULL column means the figure was MISSING at ingest — it is never written
    as 0 (§4.9). Per-field provenance, the FX rate used, reconciliation results,
    and the confidence score are stored alongside so a saved dossier reproduces
    exactly (§2.8)."""

    __tablename__ = "company_financials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    basis: Mapped[str] = mapped_column(String, nullable=False, default="consolidated")
    price_currency: Mapped[str] = mapped_column(String, nullable=False, default="INR")
    financial_currency: Mapped[str] = mapped_column(String, nullable=False, default="INR")
    fx_rate: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    fx_as_of: Mapped[str] = mapped_column(String, nullable=True)

    # canonical money figures (INR absolute rupees); NULL = missing, never 0
    price: Mapped[float] = mapped_column(Float, nullable=True)
    market_cap: Mapped[float] = mapped_column(Float, nullable=True)
    revenue: Mapped[float] = mapped_column(Float, nullable=True)
    ebitda: Mapped[float] = mapped_column(Float, nullable=True)
    ebit: Mapped[float] = mapped_column(Float, nullable=True)
    pat: Mapped[float] = mapped_column(Float, nullable=True)
    depreciation_amortisation: Mapped[float] = mapped_column(Float, nullable=True)
    capex: Mapped[float] = mapped_column(Float, nullable=True)
    fcf: Mapped[float] = mapped_column(Float, nullable=True)
    borrowings_ex_leases: Mapped[float] = mapped_column(Float, nullable=True)
    lease_liabilities: Mapped[float] = mapped_column(Float, nullable=True)
    cash: Mapped[float] = mapped_column(Float, nullable=True)
    current_investments: Mapped[float] = mapped_column(Float, nullable=True)
    equity_book_value: Mapped[float] = mapped_column(Float, nullable=True)

    # per-share / ratio figures
    trailing_eps: Mapped[float] = mapped_column(Float, nullable=True)
    book_value_per_share: Mapped[float] = mapped_column(Float, nullable=True)
    dividend_per_share: Mapped[float] = mapped_column(Float, nullable=True)
    return_on_equity: Mapped[float] = mapped_column(Float, nullable=True)
    diluted_weighted_shares: Mapped[float] = mapped_column(Float, nullable=True)
    basic_shares: Mapped[float] = mapped_column(Float, nullable=True)

    sector: Mapped[str] = mapped_column(String, nullable=True)
    industry: Mapped[str] = mapped_column(String, nullable=True)
    is_loss_maker: Mapped[bool] = mapped_column(Integer, nullable=False, default=0)

    # metadata kept as JSON: per-field provenance, reconciliation results
    provenance: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    reconciliations: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


class ValuationSettings(Base):
    """The user's editable weights and DCF assumptions, persisted between
    runs so the Weights tab remembers where they left it. One row per
    ticker; upserted on save."""

    __tablename__ = "valuation_settings"

    ticker: Mapped[str] = mapped_column(String, primary_key=True)
    dcf_weight: Mapped[float] = mapped_column(Float, nullable=False, default=0.6)
    multiples_weight: Mapped[float] = mapped_column(Float, nullable=False, default=0.4)
    initial_growth_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.10)
    terminal_growth_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.04)
    wacc: Mapped[float] = mapped_column(Float, nullable=False, default=0.11)
    projection_years: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ValuationAssumptionSet(Base):
    """Phase 2 workbench state: the user's editable assumption set for a ticker
    — chosen archetype/method plus the per-method inputs (segments, sliders,
    multiples). Stored so the workbench reopens where the user left it (§3.4).
    One row per ticker, upserted on save; reset-to-defaults deletes the row."""

    __tablename__ = "valuation_assumption_set"

    ticker: Mapped[str] = mapped_column(String, primary_key=True)
    archetype: Mapped[str] = mapped_column(String, nullable=True)
    assumptions: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ManualDatum(Base):
    """A single user-entered figure (ORVE roadmap Phase 3 §2.1): segment splits,
    forward EPS, peer-average forward P/E, or a fill-in for a missing
    balance-sheet line. Uses the SAME provenance contract as the auto-ingested
    CompanyFinancials data (app/data/contract.py) — source is always
    user_entered or estimate, never silently promoted to verified.

    One row per (ticker, field); upserted on save. `field` is a dotted path so
    this single table covers both top-level dataset overrides (e.g.
    "current_investments") and per-method inputs (e.g. "peer_pe.forward_eps")."""

    __tablename__ = "manual_datum"
    __table_args__ = (UniqueConstraint("ticker", "field", name="uq_manual_datum_ticker_field"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    field: Mapped[str] = mapped_column(String, nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String, nullable=False, default="INR")
    source: Mapped[str] = mapped_column(String, nullable=False, default="user_entered")
    as_of: Mapped[str] = mapped_column(String, nullable=False)
    rationale: Mapped[str] = mapped_column(String, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ScreenerCache(Base):
    """Cached screener.in scrape result (Phase 3 §3). TTL-checked in
    app/data/screener.py — screener.in has no public API and an unclear ToS
    stance on scraping, so we cache aggressively (6h) and rate-limit requests
    to be a respectful, infrequent caller, not a load generator."""

    __tablename__ = "screener_cache"

    ticker: Mapped[str] = mapped_column(String, primary_key=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=True)  # None means "fetch failed, cache the failure briefly"


class ConeObservation(Base):
    """One logged volatility-cone band, for the calibration tracker (§8).

    Logged at prediction time with target_date taken directly from the
    real trading-day index of price_history (horizon_days forward) — this
    is automatically NSE-holiday-calendar-correct since it's a real traded
    date, not a generic calendar-day offset. Resolved later (closed=True)
    once that date's actual close is available, never edited before then.
    Descriptive bookkeeping only — nothing here feeds back into the model
    (no auto weight-tuning loop)."""

    __tablename__ = "cone_observation"
    __table_args__ = (
        UniqueConstraint("ticker", "as_of_date", "horizon_days", name="uq_cone_obs_ticker_asof_horizon"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    as_of_date: Mapped[str] = mapped_column(String, nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    price_at_prediction: Mapped[float] = mapped_column(Float, nullable=False)
    lower_1sigma: Mapped[float] = mapped_column(Float, nullable=False)
    upper_1sigma: Mapped[float] = mapped_column(Float, nullable=False)
    lower_2sigma: Mapped[float] = mapped_column(Float, nullable=False)
    upper_2sigma: Mapped[float] = mapped_column(Float, nullable=False)
    target_date: Mapped[str] = mapped_column(String, nullable=False)
    closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    actual_price: Mapped[float] = mapped_column(Float, nullable=True)
    within_1sigma: Mapped[bool] = mapped_column(Boolean, nullable=True)
    within_2sigma: Mapped[bool] = mapped_column(Boolean, nullable=True)


class DossierSnapshot(Base):
    """A saved, reproducible dossier (§2.8): input data + as_of dates +
    assumption set + code version, bundled so re-opening reproduces the exact
    numbers. Append-only history per ticker."""

    __tablename__ = "dossier_snapshot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    code_version: Mapped[str] = mapped_column(String, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)


class User(Base):
    """A user of the ORVE research terminal. Each user gets their own
    independent universe, portfolio, and alerts. No auth system — the
    user_id is auto-generated on first visit and stored in localStorage."""

    __tablename__ = "orve_user"

    user_id: Mapped[str] = mapped_column(String, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class VedaUniverseStock(Base):
    """A stock in the user's VEDA universe/watchlist (Phase 5 §9).
    Each user has their own independent universe — one row per (user_id, ticker).
    New users start with an empty universe."""

    __tablename__ = "veda_universe_stock"
    __table_args__ = (
        PrimaryKeyConstraint("user_id", "ticker", name="pk_veda_universe_user_ticker"),
    )

    user_id: Mapped[str] = mapped_column(String, nullable=False)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    company_name: Mapped[str] = mapped_column(String, nullable=True)
    sector: Mapped[str] = mapped_column(String, nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_analyzed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Integer, nullable=False, default=1)


class VedaRankingSnapshot(Base):
    """Cached result of running ORACLE's analysis engine on one stock in the
    universe. One row per (ticker, analysis_run) — re-analyzing updates the
    latest row or inserts a new one with a new run_id. Stores the key ranking
    fields the VEDA dashboard displays, plus the raw analysis JSON for drill-
    down."""

    __tablename__ = "veda_ranking_snapshot"
    __table_args__ = (
        UniqueConstraint("ticker", "run_id", name="uq_veda_rank_ticker_run"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    run_id: Mapped[str] = mapped_column(String, nullable=False)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Ranking fields (denormalized for fast sorting)
    company_name: Mapped[str] = mapped_column(String, nullable=True)
    sector: Mapped[str] = mapped_column(String, nullable=True)
    current_price: Mapped[float] = mapped_column(Float, nullable=True)
    fair_value_base: Mapped[float] = mapped_column(Float, nullable=True)
    upside_pct: Mapped[float] = mapped_column(Float, nullable=True)
    margin_of_safety_pct: Mapped[float] = mapped_column(Float, nullable=True)
    mos_flag: Mapped[bool] = mapped_column(Integer, nullable=False, default=0)
    archetype: Mapped[str] = mapped_column(String, nullable=True)
    annualized_vol: Mapped[float] = mapped_column(Float, nullable=True)
    signal_score: Mapped[str] = mapped_column(String, nullable=True)
    liquidity_reliable: Mapped[bool] = mapped_column(Integer, nullable=False, default=1)
    confidence: Mapped[float] = mapped_column(Float, nullable=True)

    # Full analysis JSON for drill-down (same shape as /api/analyze response)
    raw_analysis: Mapped[dict] = mapped_column(JSON, nullable=True)

    # Error state — if analysis failed, store the error rather than crashing
    error: Mapped[str] = mapped_column(String, nullable=True)

    @property
    def is_error(self) -> bool:
        return self.error is not None


class VedaCatalystEvent(Base):
    """A catalyst or special-situation event for a stock, entered manually
    by the user or surfaced from exchange filings (Phase 5 §9)."""

    __tablename__ = "veda_catalyst_event"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    event_type: Mapped[str] = mapped_column(
        String, nullable=False,
        comment="new_order | contract_win | fund_raise | capacity_expansion | "
                "promoter_buying | hni_buying | acquisition | partnership | "
                "launch | regulatory | management_change | other",
    )
    headline: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    source_url: Mapped[str] = mapped_column(String, nullable=True)
    event_date: Mapped[str] = mapped_column(String, nullable=False)  # ISO date
    estimated_value_inr: Mapped[float] = mapped_column(Float, nullable=True)
    materiality: Mapped[str] = mapped_column(
        String, nullable=True, comment="high | medium | low"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class PriceAlert(Base):
    """A user-set price alert for a stock.

    direction: "above" — fires when price >= target_price
               "below" — fires when price <= target_price

    triggered_at is null until the scheduler fires the alert. Once triggered
    the alert is kept for 7 days so the user can see what fired while they
    were away, then cleaned up.
    """

    __tablename__ = "price_alert"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String, nullable=False, default="default", index=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False, index=True)
    target_price: Mapped[float] = mapped_column(Float, nullable=False)
    direction: Mapped[str] = mapped_column(String, nullable=False)  # "above" | "below"
    note: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc))
    triggered_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    triggered_price: Mapped[float] = mapped_column(Float, nullable=True)
    seen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class VedaPortfolioHolding(Base):
    """A stock the user holds in their paper portfolio. Tracks position
    size and cost basis. No auto-trading (§9) — the user enters holdings
    manually and VEDA reports aggregate exposure, sector concentration,
    and how the portfolio's stocks rank."""

    __tablename__ = "veda_portfolio_holding"
    __table_args__ = (
        PrimaryKeyConstraint("user_id", "ticker", name="pk_veda_holding_user_ticker"),
    )

    user_id: Mapped[str] = mapped_column(String, nullable=False, default="default")
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    shares: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    avg_cost_per_share: Mapped[float] = mapped_column(Float, nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc))


class VedaStoredReport(Base):
    """Pre-generated EOD/EOW/Macro report stored by the APScheduler cron job.
    The API serves the latest stored report for each type, falling back to
    on-the-fly generation if none exists."""

    __tablename__ = "veda_stored_report"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_type: Mapped[str] = mapped_column(String, nullable=False)  # "eod" | "eow" | "macro"
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc))
    content: Mapped[dict] = mapped_column(JSON, nullable=False)
    period_start: Mapped[str] = mapped_column(String, nullable=True)  # "2026-07-01" etc.


class OrveScoreSnapshot(Base):
    """A point-in-time record of a stock's ORVE Score, captured whenever the
    stock is analysed. This is the foundation of honest forward-testing: we log
    the score + price today, then measure realised forward returns as each
    cohort matures (30 / 90 / 180 / 365 days). No look-ahead, no survivorship
    bias — evidence accumulates from the day tracking begins.

    One row per (ticker, calendar day) — re-analysing the same stock on the same
    day updates the row rather than inflating a single day into many cohorts.
    """

    __tablename__ = "orve_score_snapshot"
    __table_args__ = (
        UniqueConstraint("ticker", "snapshot_date", name="uq_orve_score_ticker_day"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False)
    snapshot_date: Mapped[str] = mapped_column(String, nullable=False)  # ISO "YYYY-MM-DD"
    captured_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc))

    company_name: Mapped[str] = mapped_column(String, nullable=True)
    sector: Mapped[str] = mapped_column(String, nullable=True)
    orve_score: Mapped[float] = mapped_column(Float, nullable=False)
    verdict: Mapped[str] = mapped_column(String, nullable=True)  # BUY | WATCH | AVOID
    price_at_snapshot: Mapped[float] = mapped_column(Float, nullable=True)
    pillars: Mapped[dict] = mapped_column(JSON, nullable=True)  # {value, quality, moat, safety, growth}


class OrveScoreAlert(Base):
    """Fires when a tracked stock's ORVE verdict flips or its score moves
    materially between two snapshots. Generated by the scheduler from
    OrveScoreSnapshot history; surfaced in the UI like price alerts."""

    __tablename__ = "orve_score_alert"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String, nullable=True)
    kind: Mapped[str] = mapped_column(String, nullable=False)  # "verdict_flip" | "score_move"
    old_score: Mapped[float] = mapped_column(Float, nullable=True)
    new_score: Mapped[float] = mapped_column(Float, nullable=True)
    old_verdict: Mapped[str] = mapped_column(String, nullable=True)
    new_verdict: Mapped[str] = mapped_column(String, nullable=True)
    detail: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc))
    seen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class DecisionLog(Base):
    """Records *why* the user bought or sold a stock — the thesis at decision time.
    At review milestones (30/90/180d) the app confronts the user: which drivers
    held, which triggers fired, and whether the original thesis is still intact."""

    __tablename__ = "decision_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String, nullable=False, default="default", index=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String, nullable=True)

    action: Mapped[str] = mapped_column(String, nullable=False)  # "BUY" | "SELL" | "WATCH"
    price_at_decision: Mapped[float] = mapped_column(Float, nullable=True)
    quantity: Mapped[float] = mapped_column(Float, nullable=True)

    orve_score: Mapped[float] = mapped_column(Float, nullable=True)
    verdict: Mapped[str] = mapped_column(String, nullable=True)
    fair_value: Mapped[float] = mapped_column(Float, nullable=True)
    margin_of_safety_pct: Mapped[float] = mapped_column(Float, nullable=True)

    # Thesis snapshot at decision time
    drivers: Mapped[list] = mapped_column(JSON, nullable=True)   # [str] key thesis drivers
    triggers: Mapped[list] = mapped_column(JSON, nullable=True)  # [str] watch triggers
    pillars: Mapped[dict] = mapped_column(JSON, nullable=True)   # {value, quality, moat, safety, growth}
    notes: Mapped[str] = mapped_column(Text, nullable=True)      # user free text

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc))
    reviewed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class ConcallSummary(Base):
    """Stores LLM-generated summaries of concall transcripts and quarter-over-quarter deltas."""

    __tablename__ = "concall_summary"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String, nullable=True)
    quarter: Mapped[str] = mapped_column(String, nullable=False)        # e.g. "Q2 FY25"
    doc_date: Mapped[str] = mapped_column(String, nullable=True)        # ISO date string
    doc_subject: Mapped[str] = mapped_column(String, nullable=True)
    pdf_url: Mapped[str] = mapped_column(String, nullable=True)
    text_excerpt: Mapped[str] = mapped_column(Text, nullable=True)      # first 3000 chars
    summary_json: Mapped[dict] = mapped_column(JSON, nullable=True)     # full LLM output
    fetched_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class AssumptionOutcome(Base):
    """Tracks how a user's saved Workbench assumptions compared to what actually happened.
    Populated by a scheduler job that checks tickers with saved assumptions > 1yr old."""

    __tablename__ = "assumption_outcome"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String, nullable=True)
    assumption_key: Mapped[str] = mapped_column(String, nullable=False)  # e.g. "ebitda_growth"
    assumed_value: Mapped[float] = mapped_column(Float, nullable=True)
    actual_value: Mapped[float] = mapped_column(Float, nullable=True)
    error: Mapped[float] = mapped_column(Float, nullable=True)  # actual - assumed
    saved_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)  # when assumption was saved
    measured_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc))
