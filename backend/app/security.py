"""Authorization. Simple on purpose: two ways in, both checked here.

1. X-API-Key: one shared secret from .env (agent, bot, scripts).
2. Authorization: Bearer <token>: short-lived signed token issued by POST /auth/login (admin panel).
   The browser only ever holds this token, never the API key, so no secret ends up in the frontend bundle.
"""
import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
_bearer = HTTPBearer(auto_error=False)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _sign(body: str) -> str:
    return _b64(hmac.new(settings.api_secret_key.encode(), body.encode(), hashlib.sha256).digest())


def issue_token(now: float | None = None) -> tuple[str, int]:
    """Returns (token, expires_at). Token = base64(payload).HMAC-SHA256(payload); stateless, nothing stored."""
    exp = int((now if now is not None else time.time()) + settings.session_ttl_seconds)
    body = _b64(json.dumps({"exp": exp, "sub": "admin"}).encode())
    return f"{body}.{_sign(body)}", exp


def verify_token(token: str, now: float | None = None) -> bool:
    if len(settings.api_secret_key) < 16:  # no usable signing key configured: nothing can be valid
        return False
    body, _, sig = token.partition(".")
    if not body or not hmac.compare_digest(sig.encode(), _sign(body).encode()):
        return False
    try:
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return int(payload["exp"]) > (now if now is not None else time.time())
    except (ValueError, KeyError, TypeError):
        return False


def check_password(password: str) -> bool:
    if not settings.admin_password:
        return False
    # compare_digest: constant-time comparison, no timing side channel
    return secrets.compare_digest(password.encode(), settings.admin_password.encode())


def require_api_key(
    key: str | None = Security(_api_key_header),
    bearer: HTTPAuthorizationCredentials | None = Security(_bearer),
) -> None:
    if key and secrets.compare_digest(key.encode(), settings.api_admin_token.encode()):
        return
    if bearer and verify_token(bearer.credentials):
        return
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
