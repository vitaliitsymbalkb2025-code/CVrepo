"""Two-step writes: a changing tool only PROPOSES; `confirm_action(token)` executes.

Why: the same rule as in the agent ("changes data only after an explicit yes"), enforced in code.
The token is single-use, expires, and is bound to the exact validated action that was shown.
A client such as Claude Desktop additionally asks the human to approve every tool call, so the human
sees both the proposal (summary) and the confirm call.
"""
from __future__ import annotations

import secrets
import time
from dataclasses import dataclass

from confectionery_agent.tools import Prepared

MAX_PENDING = 20


@dataclass
class Proposal:
    tool: str
    args: dict
    prepared: Prepared
    expires: float


class ProposalStore:
    def __init__(self, ttl: int, clock=time.monotonic) -> None:
        self.ttl, self._clock = ttl, clock
        self._items: dict[str, Proposal] = {}

    def _purge(self) -> None:
        now = self._clock()
        for k in [k for k, p in self._items.items() if p.expires <= now]:
            del self._items[k]

    def add(self, tool: str, args: dict, prepared: Prepared) -> str:
        self._purge()
        while len(self._items) >= MAX_PENDING:  # drop the oldest, never grow without bound
            del self._items[next(iter(self._items))]
        token = secrets.token_urlsafe(9)
        self._items[token] = Proposal(tool, args, prepared, self._clock() + self.ttl)
        return token

    def pop(self, token: str) -> Proposal | None:
        """Single use: the token disappears whether it is confirmed or cancelled."""
        self._purge()
        return self._items.pop(token.strip(), None)
