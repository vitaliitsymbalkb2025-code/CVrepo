"""CLI for checking the agent.

  python -m confectionery_agent chat                       interactive dialog
  python -m confectionery_agent ask "що закінчується?"     one question
  python -m confectionery_agent tool get_stock '{"low_only": true}'   call a tool directly (no LLM)
  python -m confectionery_agent models                     list models available for your key
"""
import argparse
import json
import sys

from .backend import Backend, BackendError
from .config import Settings
from .core import Agent, Reply
from .llm import LLM, LLMError
from .tools import TOOLS, ToolError, parse_args

YES = {"так", "т", "y", "yes", "так.", "+"}
NO = {"ні", "н", "n", "no", "ні.", "-"}


def build(settings: Settings, actor: str = "agent:cli") -> Agent:
    llm = LLM(settings.llm_base_url, settings.llm_api_key, settings.llm_model)
    return Agent(llm, Backend(settings.api_url, settings.api_admin_token), settings, actor)


def confirm_loop(agent: Agent, reply: Reply) -> None:
    """Show pending actions and ask Так/Ні until the answer is clear. EOF (no terminal) counts as 'No'."""
    print(f"\nАгент: {reply.text}")
    if not reply.pending:
        return
    print("\n--- Потрібне підтвердження ---")
    for p in reply.pending:
        print(p.summary)
    while True:
        try:
            answer = input("Виконати? (Так/Ні): ").strip().lower()
        except EOFError:
            answer = "ні"
        if answer in YES or answer in NO:
            print(agent.resolve(answer in YES))
            return


def cmd_tool(agent: Agent, name: str, raw: str) -> None:
    tool = TOOLS.get(name)
    if tool is None:
        sys.exit(f"Unknown tool. Available: {', '.join(TOOLS)}")
    args = parse_args(tool, raw)
    if tool.writes(args):
        prepared = tool.prepare(agent.backend, args)  # type: ignore[misc]
        from .core import Pending

        agent.pending = [Pending(name, args.model_dump(mode="json"), prepared)]
        confirm_loop(agent, Reply("Дію підготовлено.", agent.pending))
    else:
        agent.backend.audit(agent.actor, f"agent.read.{name}", {"args": args.model_dump(mode="json")})
        print(json.dumps(tool.run(agent.backend, args), ensure_ascii=False, indent=2, default=str))


def main() -> None:
    ap = argparse.ArgumentParser(prog="confectionery_agent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("chat")
    a = sub.add_parser("ask")
    a.add_argument("text")
    t = sub.add_parser("tool")
    t.add_argument("name")
    t.add_argument("json", nargs="?", default="{}")
    sub.add_parser("models")
    ns = ap.parse_args()

    settings = Settings()
    agent = build(settings)
    try:
        if ns.cmd == "chat":
            print(f"Модель: {settings.llm_model}. Порожній рядок або Ctrl+C — вихід.")
            while True:
                try:
                    text = input("\nВи: ").strip()
                except (EOFError, KeyboardInterrupt):
                    break
                if not text:
                    break
                confirm_loop(agent, agent.ask(text))
        elif ns.cmd == "ask":
            confirm_loop(agent, agent.ask(ns.text))
        elif ns.cmd == "tool":
            cmd_tool(agent, ns.name, ns.json)
        elif ns.cmd == "models":
            print("\n".join(agent.llm.list_models()))
    except (LLMError, BackendError, ToolError) as e:
        sys.exit(f"Помилка: {e}")
