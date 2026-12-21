"""Admin panel login. One admin password from .env; the answer is a signed, expiring token."""
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import settings
from app.security import check_password, issue_token, require_api_key
from app.services import audit
from app.deps import SessionDep

router = APIRouter(prefix="/auth", tags=["auth"])

# Brute-force brake: max 5 failed logins per 5 minutes per client address (in memory: fine for one admin).
MAX_FAILS, WINDOW = 5, 300
_fails: dict[str, deque[float]] = defaultdict(deque)


class LoginIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)


@router.post("/login")
def login(body: LoginIn, request: Request, session: SessionDep):
    if len(settings.api_secret_key) < 16:  # fail closed: never issue tokens signed with a weak/empty key
        raise HTTPException(503, "Login is not configured (API_SECRET_KEY must be at least 16 characters)")
    who = request.client.host if request.client else "unknown"
    now = time.monotonic()
    attempts = _fails[who]
    while attempts and now - attempts[0] > WINDOW:
        attempts.popleft()
    if len(attempts) >= MAX_FAILS:
        raise HTTPException(429, "Too many failed attempts, try again in a few minutes")
    if not check_password(body.password):
        attempts.append(now)
        audit(session, "auth.login_failed", {"client": who})
        session.commit()
        raise HTTPException(401, "Wrong password")
    attempts.clear()
    token, exp = issue_token()
    audit(session, "auth.login", {"client": who})
    session.commit()
    return {"token": token, "expires_at": exp}


@router.get("/me", dependencies=[Depends(require_api_key)])
def me() -> dict[str, str]:
    """Token check; the chat service uses it to validate the browser's token."""
    return {"user": "admin"}
