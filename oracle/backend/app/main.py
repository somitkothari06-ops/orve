import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()

from app.api.routes import router  # noqa: E402  (after load_dotenv)
from app.api.routes_veda import router as veda_router  # noqa: E402
from app.api.safe_json import SafeJSONResponse  # noqa: E402
from app.db.session import init_db  # noqa: E402
from app.alerts.scheduler import start_scheduler, stop_scheduler  # noqa: E402

# default_response_class applies NaN/Inf sanitization to every endpoint's
# response automatically — a structural guarantee, not a per-route habit. See
# app/api/safe_json.py for why (the Tata Capital recent-IPO crash).
app = FastAPI(title="ORVE", default_response_class=SafeJSONResponse)

# In production the frontend is served same-origin (no CORS needed). In local
# dev the Vite server on :3000 talks to this API, so allow that origin. Extra
# origins can be added via ORVE_ALLOWED_ORIGINS (comma-separated) if you ever
# host the API separately.
_default_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
_env_origins = [o.strip() for o in os.environ.get("ORVE_ALLOWED_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_env_origins or _default_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()
start_scheduler()

# Build peer universe cache in the background on first startup.
# Non-blocking — app is fully usable while this runs (~2-3 min first time,
# instant on subsequent startups if cache is < 7 days old).
from app.peers.universe import ensure_universe_ready
ensure_universe_ready()

app.include_router(router, prefix="/api")
app.include_router(veda_router)


@app.get("/health")
def health():
    """Liveness + market-data freshness. `last_ingested_date` lets the frontend
    show a global 'Data as of …' banner and lets us spot a stalled ingest."""
    last = None
    try:
        from app.data import store
        last = store.last_ingested_date()
    except Exception as exc:  # noqa: BLE001 — health must never 500
        # Previously swallowed silently, making a null freshness date
        # undiagnosable without guessing — caught live when this stayed
        # null across repeated calls with no error anywhere in the logs.
        import logging
        logging.getLogger(__name__).warning("health: last_ingested_date failed: %s", exc)
        last = None
    return {"status": "ok", "last_ingested_date": last}


# --- Serve the built frontend (single-service production deploy) -------------
# The Docker build places the Vite output at backend/app/static. When present,
# serve it: real files directly, everything else falls back to index.html so the
# single-page app's client routing works. Absent in backend-only local dev.
_STATIC_DIR = Path(__file__).resolve().parent / "static"
if _STATIC_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=_STATIC_DIR / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        candidate = _STATIC_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_STATIC_DIR / "index.html")
