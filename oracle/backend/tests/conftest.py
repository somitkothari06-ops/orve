"""Shared test fixtures.

The key piece: override the Supabase JWT auth dependency (``require_user``) so
endpoint tests run without a real signed ES256 token. ``require_user`` normally
verifies a bearer token against Supabase's public JWKS; here we map the bearer
token directly to a user id (default ``"test-user"``) so tests can simulate one
or many users by simply sending different ``Authorization: Bearer <id>`` headers.

Import order matters: bind the SQLite session engine before ``app.main``'s
``load_dotenv`` could switch to a Postgres ``DATABASE_URL`` (the same reason
``test_user_isolation`` imports ``app.db.session`` first).
"""

from fastapi import Header

from app.db.session import get_session, init_db  # noqa: F401  (bind SQLite first)

init_db()

from app.main import app  # noqa: E402
from app import auth  # noqa: E402


def _fake_user(authorization: str = Header(default=None)) -> str:
    """Return the bearer token as the user id, defaulting to ``test-user``.

    The signature mirrors ``require_user`` so FastAPI still resolves the
    ``Authorization`` header the same way; we just skip the real JWT check.
    """
    if authorization and authorization.startswith("Bearer "):
        return authorization.removeprefix("Bearer ").strip()
    return "test-user"


app.dependency_overrides[auth.require_user] = _fake_user
