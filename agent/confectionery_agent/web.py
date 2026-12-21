"""HTTP front-end of the agent for the admin panel (FastAPI, run by uvicorn as the `chat` compose service).

Security model:
- The browser sends the token it got from the backend's POST /auth/login. This service does NOT know the password or the
  signing key: it asks the backend (GET /auth/me) whether the token is valid. One place decides who is the admin.
- The LLM key and API key live only in this service's environment.
- Writes follow the same rule as in the CLI and the bot: the agent only PROPOSES, and a one-time token + an explicit
  POST /chat/confirm ("Так"/"Ні") is needed to execute.
"""
from __future__ import annotations

import logging
import secrets
import threading
from typing import Callable

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .backend import BackendError
from .cli import build
from .config import Settings
from .core import Agent
from .llm import LLMError
from .tools import ToolError

log = logging.getLogger("chat")
MAX_SESSIONS = 20
SID = r"^[A-Za-z0-9_-]{8,64}$"
STALE = "Ця дія вже неактуальна (була замінена новим запитом або вже оброблена)."


class MessageIn(BaseModel):
    session_id: str = Field(pattern=SID)
    text: str = Field(min_length=1, max_length=2000)


class ResetIn(BaseModel):
    session_id: str = Field(pattern=SID)


class ConfirmIn(BaseModel):
    session_id: str = Field(pattern=SID)
    token: str = Field(min_length=1, max_length=64)
    approve: bool


class _Session:
    def __init__(self, agent: Agent) -> None:
        self.agent = agent
        self.lock = threading.Lock()
        self.token: str | None = None  # one-time confirmation token


class Sessions:
    def __init__(self, factory: Callable[[], Agent], max_sessions: int = MAX_SESSIONS) -> None:
        self._factory, self._max = factory, max_sessions
        self._items: dict[str, _Session] = {}
        self._guard = threading.Lock()

    def get(self, sid: str, create: bool = True) -> _Session | None:
        with self._guard:
            s = self._items.get(sid)
            if s is None and create:
                if len(self._items) >= self._max:  # one admin, so this is only a safety net against memory growth
                    self._items.pop(next(iter(self._items)))
                s = self._items[sid] = _Session(self._factory())
            return s

    def drop(self, sid: str) -> None:
        with self._guard:
            self._items.pop(sid, None)


# Run: uvicorn confectionery_agent.web:create_app --factory
def create_app(settings: Settings | None = None, agent_factory: Callable[[], Agent] | None = None,
               token_ok: Callable[[str], bool] | None = None) -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # httpx logs URLs; keep noise out of logs
    settings = settings or Settings()
    sessions = Sessions(agent_factory or (lambda: build(settings, actor="agent:web")))
    app = FastAPI(title="Agent chat", docs_url=None, redoc_url=None, openapi_url=None)

    def default_token_ok(authorization: str) -> bool:
        try:
            r = httpx.get(f"{settings.api_url}/auth/me", headers={"Authorization": authorization}, timeout=5.0)
        except httpx.HTTPError:
            return False
        return r.status_code == 200

    check = token_ok or default_token_ok

    def require_admin(authorization: str | None = Header(default=None)) -> None:
        if not authorization or not authorization.lower().startswith("bearer ") or not check(authorization):
            raise HTTPException(401, "Not authorized")

    def fail(e: Exception) -> HTTPException:
        if isinstance(e, (LLMError, BackendError, ToolError)):
            return HTTPException(502, str(e))
        log.exception("Unexpected error")
        return HTTPException(500, "Внутрішня помилка. Деталі записано в журнал.")

    @app.get("/chat/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/chat/message", dependencies=[Depends(require_admin)])
    def message(body: MessageIn) -> dict:
        s = sessions.get(body.session_id)
        assert s is not None
        with s.lock:
            s.token = None  # a new question invalidates old buttons (Agent.ask also cancels the pending action)
            try:
                reply = s.agent.ask(body.text)
            except Exception as e:  # noqa: BLE001 - every failure becomes a clear HTTP error, never a hang
                raise fail(e) from e
            if not reply.pending:
                return {"text": reply.text, "pending": [], "token": None}
            s.token = secrets.token_urlsafe(6)
            return {"text": reply.text, "pending": [p.summary for p in reply.pending], "token": s.token}

    @app.post("/chat/confirm", dependencies=[Depends(require_admin)])
    def confirm(body: ConfirmIn) -> dict:
        s = sessions.get(body.session_id, create=False)
        if s is None:
            return {"text": STALE}
        with s.lock:
            if s.token is None or not secrets.compare_digest(s.token, body.token) or not s.agent.pending:
                return {"text": STALE}
            s.token = None
            try:
                return {"text": s.agent.resolve(body.approve, reason="web")}
            except Exception as e:  # noqa: BLE001
                raise fail(e) from e

    @app.post("/chat/reset", dependencies=[Depends(require_admin)])
    def reset(body: ResetIn) -> dict:
        s = sessions.get(body.session_id, create=False)
        if s is not None:
            with s.lock:
                if s.agent.pending:
                    s.agent.resolve(False, reason="reset")
            sessions.drop(body.session_id)
        return {"ok": True}

    return app
