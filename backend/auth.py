"""
Clerk JWT verification for FastAPI.

In DEMO_MODE (DEMO_MODE=true) all checks are bypassed and a synthetic
tenant/user is returned so the app works without a Clerk account.
"""

import os
import time
from functools import lru_cache
from typing import Any

import httpx
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() in {"1", "true", "yes"}
_ISSUER = os.getenv("CLERK_ISSUER_URL", "").rstrip("/")
_AUDIENCE = os.getenv("CLERK_AUDIENCE") or None

# ─── JWKS caching ─────────────────────────────────────────────────────────────

_jwks_cache: dict[str, Any] = {}
_jwks_fetched_at: float = 0.0
_JWKS_TTL = 3600  # refresh signing keys every hour


def _get_jwks() -> list[dict[str, Any]]:
    global _jwks_cache, _jwks_fetched_at
    if time.time() - _jwks_fetched_at < _JWKS_TTL and _jwks_cache:
        return _jwks_cache.get("keys", [])
    if not _ISSUER:
        return []
    jwks_url = f"{_ISSUER}/.well-known/jwks.json"
    try:
        resp = httpx.get(jwks_url, timeout=10)
        resp.raise_for_status()
        _jwks_cache = resp.json()
        _jwks_fetched_at = time.time()
    except Exception:
        # Return stale cache on network errors
        pass
    return _jwks_cache.get("keys", [])


def _decode_token(token: str) -> dict[str, Any]:
    keys = _get_jwks()
    if not keys:
        raise HTTPException(status_code=401, detail="Auth service unavailable")

    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    matching = [k for k in keys if k.get("kid") == kid]
    if not matching:
        raise HTTPException(status_code=401, detail="Unknown signing key")

    public_key = jwt.algorithms.RSAAlgorithm.from_jwk(matching[0])
    options = {"require": ["sub", "exp", "iat"]}
    kwargs: dict[str, Any] = {
        "algorithms": ["RS256"],
        "options": options,
    }
    if _ISSUER:
        kwargs["issuer"] = _ISSUER
    if _AUDIENCE:
        kwargs["audience"] = _AUDIENCE

    try:
        return jwt.decode(token, public_key, **kwargs)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail=f"Invalid token: {exc}")


# ─── Tenant info ──────────────────────────────────────────────────────────────

class TenantInfo:
    def __init__(self, user_id: str, org_id: str | None = None, demo: bool = False):
        self.user_id = user_id
        self.org_id = org_id
        self.demo = demo

    @property
    def tenant_id(self) -> str:
        """Scope data by org (multi-tenant) or fall back to user."""
        return self.org_id or self.user_id


_DEMO_TENANT = TenantInfo(user_id="demo_user", org_id="demo_org", demo=True)

# ─── FastAPI dependency ────────────────────────────────────────────────────────

_bearer = HTTPBearer(auto_error=False)


def require_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> TenantInfo:
    if _DEMO_MODE:
        return _DEMO_TENANT

    if not credentials:
        raise HTTPException(status_code=401, detail="Authorization header required")

    claims = _decode_token(credentials.credentials)
    org_id = (
        claims.get("org_id")
        or claims.get("azp")  # some Clerk setups put org in azp
        or None
    )
    return TenantInfo(user_id=claims["sub"], org_id=org_id)


def optional_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> TenantInfo:
    """Like require_auth but returns demo tenant instead of 401 when no token."""
    if _DEMO_MODE or not credentials:
        return _DEMO_TENANT
    return require_auth(request, credentials)
