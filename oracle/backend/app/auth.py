"""Server-side Supabase JWT verification.

Every personal-data endpoint (portfolio, decision journal, price alerts,
watchlist) previously trusted a client-supplied `user_id` query parameter
with no verification at all — anyone who knew or guessed another user's
UUID could read or modify that person's data (a straightforward IDOR: the
UUID was generated per-browser in localStorage, not even tied to who was
actually logged in via Supabase). This module closes that gap.

`require_user()` is a FastAPI dependency: it verifies the bearer token's
signature and expiry, then returns the token's `sub` claim (Supabase's own
user UUID) as the ONLY trustworthy user identity for the rest of the
request. Route handlers must use this value, not any client-sent user_id,
for every personal-data lookup/write.

Verification uses Supabase's public JWKS endpoint (ES256) rather than a
shared HS256 secret — this project's Supabase instance publishes an
asymmetric signing key at /auth/v1/.well-known/jwks.json, so tokens can be
verified with the PUBLIC key alone. No secret to provision, store, or
rotate on our side. PyJWKClient caches the fetched key and only re-fetches
on a `kid` it hasn't seen (e.g. after Supabase rotates keys).
"""

from __future__ import annotations

import os

import jwt
from fastapi import Header, HTTPException

_SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://iiapdvqsmwsvytlzqmav.supabase.co")
_JWKS_URL = f"{_SUPABASE_URL}/auth/v1/.well-known/jwks.json"

_jwk_client: "jwt.PyJWKClient | None" = None


def _get_jwk_client() -> "jwt.PyJWKClient":
    global _jwk_client
    if _jwk_client is None:
        _jwk_client = jwt.PyJWKClient(_JWKS_URL, cache_keys=True)
    return _jwk_client


def require_user(authorization: str = Header(default=None)) -> str:
    """FastAPI dependency — verifies the bearer token and returns the
    authenticated Supabase user id (the `sub` claim). Raises 401 on any
    missing/invalid/expired token so the endpoint never runs unauthenticated."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or malformed Authorization header")

    token = authorization.removeprefix("Bearer ").strip()
    try:
        signing_key = _get_jwk_client().get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256"],
            audience="authenticated",
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired — please sign in again")
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail=f"Invalid session token: {exc}")
    except Exception as exc:  # noqa: BLE001 — JWKS fetch/network issues surface as 401, not 500
        raise HTTPException(status_code=401, detail=f"Could not verify session token: {exc}")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Token missing user id")
    return user_id
