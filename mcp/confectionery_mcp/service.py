"""Tool logic of the MCP server, independent of the MCP transport (so it is easy to test)."""
from __future__ import annotations

import json
from typing import Any

from confectionery_agent.backend import Backend, BackendError
from confectionery_agent.tools import TOOLS, ToolError, parse_args

from .actions import ProposalStore

CONFIRM = "confirm_action"
CANCEL = "cancel_action"
_TOKEN_SCHEMA = {"type": "object", "properties": {"token": {"type": "string", "description": "Token from the proposal"}},
                 "required": ["token"]}


class McpError(Exception):
    """Reported to the MCP client as a tool error (isError=true)."""


def _dump(obj: Any) -> str:
    s = json.dumps(obj, ensure_ascii=False, default=str, indent=2)
    return s if len(s) <= 20000 else s[:20000] + "\n... [truncated]"


class Service:
    def __init__(self, backend: Backend, actor: str, store: ProposalStore) -> None:
        self.backend, self.actor, self.store = backend, actor, store
        self.client = "unknown"  # MCP client name, set by the server after initialize; goes to audit_log

    # ---- catalogue ----
    def catalogue(self) -> list[dict]:
        """name, description, JSON schema, read_only flag: reuses the agent's tool definitions."""
        out = []
        for t in TOOLS.values():
            desc = t.description
            if t.prepare is not None:
                desc += (" MCP: this does NOT change anything yet. It returns a summary and a token; show the summary to the "
                         f"user and call {CONFIRM} with the token only after the user explicitly agrees.")
            out.append({"name": t.name, "description": desc, "schema": t.schema, "read_only": t.prepare is None})
        out.append({"name": CONFIRM, "description": "Execute a change that was proposed by another tool. Call ONLY after the "
                    "user has seen the summary and said yes. The token is single-use and expires in a few minutes.",
                    "schema": _TOKEN_SCHEMA, "read_only": False})
        out.append({"name": CANCEL, "description": "Drop a proposed change without executing it.", "schema": _TOKEN_SCHEMA,
                    "read_only": True})
        return out

    # ---- calls ----
    def call(self, name: str, arguments: dict | None) -> str:
        try:
            if name == CONFIRM:
                return self._confirm(arguments or {}, approve=True)
            if name == CANCEL:
                return self._confirm(arguments or {}, approve=False)
            tool = TOOLS.get(name)
            if tool is None:
                raise McpError(f"Unknown tool '{name}'")
            args = parse_args(tool, arguments or {})
            dumped = args.model_dump(mode="json")
            if tool.writes(args):
                prepared = tool.prepare(self.backend, args)  # type: ignore[misc]  # validates against live data, writes nothing
                token = self.store.add(name, dumped, prepared)
                self._audit(f"propose.{name}", {"args": dumped}, None)
                return _dump({"status": "awaiting_confirmation", "executed": False, "summary": prepared.summary,
                              "token": token, "next": f"Show the summary to the user. If they agree, call {CONFIRM} with this token."})
            self._audit(f"read.{name}", {"args": dumped})
            return _dump(tool.run(self.backend, args))  # type: ignore[misc]
        except (ToolError, BackendError) as e:
            raise McpError(str(e)) from e

    def _confirm(self, arguments: dict, approve: bool) -> str:
        token = arguments.get("token")
        if not isinstance(token, str) or not token:
            raise McpError("token is required")
        p = self.store.pop(token)
        if p is None:
            raise McpError("Unknown, already used or expired token. Propose the change again.")
        self._audit(f"write.{p.tool}", {"args": p.args}, approve)
        if not approve:
            return _dump({"status": "cancelled", "tool": p.tool})
        result = p.prepared.execute()
        return _dump({"status": "executed", "tool": p.tool, "result": result})

    def _audit(self, action: str, payload: dict, confirmed: bool | None = None) -> None:
        try:
            self.backend.audit(self.actor, f"mcp.{action}", {**payload, "client": self.client}, confirmed=confirmed)
        except BackendError:
            # Journal unavailable: refuse to act without a trace.
            raise McpError("Audit log is unavailable, action refused")
