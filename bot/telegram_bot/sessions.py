"""Framework-independent chat logic: one Agent per chat, confirmation tokens, per-chat lock.

The agent is synchronous (httpx + openai), so every call runs in a worker thread to keep the event loop free.
A confirmation button carries a one-time token: a stale button (old message, or after a new question) does nothing.
"""
from __future__ import annotations

import asyncio
import secrets
from dataclasses import dataclass, field
from typing import Callable

from confectionery_agent.core import Agent

STALE = "Ця дія вже неактуальна (була замінена новим запитом або вже оброблена)."


@dataclass
class Outcome:
    text: str
    token: str | None = None  # set when the user must press Так/Ні


@dataclass
class _Session:
    agent: Agent
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    token: str | None = None


class Sessions:
    def __init__(self, agent_factory: Callable[[str], Agent], max_sessions: int = 200) -> None:
        self._factory = agent_factory
        self._max = max_sessions
        self._sessions: dict[int, _Session] = {}

    def _get(self, chat_id: int, user_id: int) -> _Session:
        s = self._sessions.get(chat_id)
        if s is None:
            if len(self._sessions) >= self._max:  # whitelist keeps this tiny; the cap is a safety net
                self._sessions.pop(next(iter(self._sessions)))
            s = self._sessions[chat_id] = _Session(self._factory(f"agent:telegram:{user_id}"))
        return s

    async def ask(self, chat_id: int, user_id: int, text: str) -> Outcome:
        s = self._get(chat_id, user_id)
        async with s.lock:
            s.token = None  # a new question invalidates old buttons (Agent.ask also cancels the pending action)
            reply = await asyncio.to_thread(s.agent.ask, text)
            if not reply.pending:
                return Outcome(reply.text)
            s.token = secrets.token_urlsafe(6)
            summary = "\n".join(f"• {p.summary}" for p in reply.pending)
            return Outcome(f"{reply.text}\n\nПотрібне підтвердження:\n{summary}", s.token)

    async def decide(self, chat_id: int, user_id: int, token: str, approved: bool) -> str:
        s = self._sessions.get(chat_id)
        if s is None:
            return STALE
        async with s.lock:
            if s.token is None or not secrets.compare_digest(s.token, token) or not s.agent.pending:
                return STALE
            s.token = None
            return await asyncio.to_thread(s.agent.resolve, approved)

    async def reset(self, chat_id: int) -> None:
        s = self._sessions.pop(chat_id, None)
        if s and s.agent.pending:
            async with s.lock:
                await asyncio.to_thread(s.agent.resolve, False, "reset")
