"""Agent loop. Key design: confirmation is enforced IN CODE, not by asking the model nicely.

A tool that changes data never runs inside the loop. It is validated, stored as a Pending action and the model
receives "awaiting confirmation". Only Agent.resolve(True), called by the UI after the human answered "Так",
executes it. Every tool call and every decision is journaled to audit_log via the backend.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .backend import Backend, BackendError
from .config import Settings
from .llm import LLM
from .prompts import system_prompt
from .tools import TOOLS, Prepared, ToolError, parse_args, specs

MAX_RESULT_CHARS = 8000


@dataclass
class Pending:
    tool: str
    args: dict
    prepared: Prepared

    @property
    def summary(self) -> str:
        return self.prepared.summary


@dataclass
class Reply:
    text: str
    pending: list[Pending] = field(default_factory=list)


def _dump(obj: Any) -> str:
    s = json.dumps(obj, ensure_ascii=False, default=str)
    return s if len(s) <= MAX_RESULT_CHARS else s[:MAX_RESULT_CHARS] + '... [truncated]'


class Agent:
    def __init__(self, llm: LLM, backend: Backend, settings: Settings, actor: str = "agent:cli") -> None:
        self.llm, self.backend, self.settings, self.actor = llm, backend, settings, actor
        self.messages: list[dict] = []
        self.pending: list[Pending] = []

    # ---------- public API (used by CLI now, Telegram bot and web panel later) ----------
    def ask(self, text: str) -> Reply:
        if self.pending:  # a new question while an action waits = the user did not confirm it
            self.resolve(False, reason="superseded")
        self.messages.append({"role": "user", "content": text})
        for _ in range(self.settings.max_tool_rounds):
            msg = self.llm.chat([{"role": "system", "content": system_prompt()}, *self._window()], specs())
            calls = msg.tool_calls or []
            self.messages.append(self._assistant_dict(msg))
            if not calls:
                return Reply(msg.content or "(порожня відповідь)", list(self.pending))
            for i, tc in enumerate(calls):
                self.messages.append({"role": "tool", "tool_call_id": tc.id or f"call_{i}", "content": self._run_call(tc)})
        return Reply("Забагато кроків без результату, спробуйте сформулювати запит простіше.", list(self.pending))

    def resolve(self, approved: bool, reason: str = "user") -> str:
        """Execute (approved) or drop the pending actions. Returns a human-readable result."""
        pending, self.pending = self.pending, []
        out = []
        for p in pending:
            self.backend.audit(self.actor, f"agent.write.{p.tool}", {"args": p.args, "reason": reason}, confirmed=approved)
            if not approved:
                out.append(f"Скасовано: {p.tool}")
                continue
            try:
                out.append(self._describe(p, p.prepared.execute()))
            except (BackendError, ToolError) as e:
                out.append(f"Не вдалося виконати {p.tool}: {e}")
        text = "\n".join(out)
        if pending:
            self.messages.append({"role": "user", "content": f"[system] User {'confirmed' if approved else 'declined'} the pending action. Result: {text}"})
        return text

    # ---------- internals ----------
    def _run_call(self, tc: Any) -> str:
        name = tc.function.name
        tool = TOOLS.get(name)
        try:
            if tool is None:
                raise ToolError(f"Unknown tool '{name}'")
            args = parse_args(tool, tc.function.arguments)
            dumped = args.model_dump(mode="json")
            if tool.writes(args):
                prepared = tool.prepare(self.backend, args)  # type: ignore[misc]
                self.pending.append(Pending(name, dumped, prepared))
                self.backend.audit(self.actor, f"agent.propose.{name}", {"args": dumped}, confirmed=None)
                return _dump({"status": "awaiting_user_confirmation", "executed": False, "summary": prepared.summary,
                              "note": "NOT executed yet. Tell the user it awaits their confirmation."})
            self.backend.audit(self.actor, f"agent.read.{name}", {"args": dumped})
            return _dump(tool.run(self.backend, args))  # type: ignore[misc]
        except (ToolError, BackendError) as e:
            return _dump({"error": str(e)})

    def _window(self) -> list[dict]:
        """Last N messages, cut so the window starts at a user message (no orphan tool results)."""
        tail = self.messages[-self.settings.history_limit:]
        for i, m in enumerate(tail):
            if m["role"] == "user":
                return tail[i:]
        return tail

    @staticmethod
    def _assistant_dict(msg: Any) -> dict:
        d: dict = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            d["tool_calls"] = []
            for i, tc in enumerate(msg.tool_calls):
                call = {"id": tc.id or f"call_{i}", "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments or "{}"}}
                # Gemini 3 requires its "thought_signature" echoed back with the tool call (else HTTP 400)
                extra = (getattr(tc, "model_extra", None) or {}).get("extra_content")
                if extra:
                    call["extra_content"] = extra
                d["tool_calls"].append(call)
        return d

    @staticmethod
    def _describe(p: Pending, result: Any) -> str:
        if p.tool == "create_order":
            return f"✅ Замовлення #{result['id']} створено, сума {result['total']}."
        if p.tool == "update_order_status":
            return f"✅ Замовлення #{result['id']}: статус тепер «{result['status']}»."
        if p.tool == "plan_production":
            return "✅ Створено партій: " + ", ".join(f"#{b['id']}" for b in result)
        if p.tool in ("create_raw_material", "create_product"):
            return f"✅ Додано: {result.get('sku') or result['name']} (#{result['id']})."
        if p.tool == "create_batch":
            return f"✅ Партію #{result['id']} створено."
        if p.tool == "update_batch_status":
            return f"✅ Партія #{result['id']}: статус тепер «{result['status']}»."
        if p.tool == "adjust_stock":
            return f"✅ Залишок змінено, тепер {result['stock_qty']}."
        return f"✅ Виконано: {p.tool}"
