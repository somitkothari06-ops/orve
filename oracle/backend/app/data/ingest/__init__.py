"""Market-data ingestion jobs (Phase 2+). Each job writes to market_data.db
via app.data.store; the FastAPI app never ingests inline on user requests."""
