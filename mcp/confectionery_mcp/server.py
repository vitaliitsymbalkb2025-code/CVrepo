"""MCP server (stdio) for Claude Desktop / Claude Code.  Run: python -m confectionery_mcp"""
from __future__ import annotations

import asyncio

import mcp.types as types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from confectionery_agent.backend import Backend

from .actions import ProposalStore
from .config import Settings
from .service import Service


def build_server(service: Service) -> Server:
    server = Server("confectionery-stock", instructions=(
        "Stock, orders, batches and purchases of a small confectionery-ingredients workshop. "
        "Read tools run at once. Tools that change data only propose: show the summary to the user and call "
        "confirm_action only after an explicit yes. Never invent SKUs or ids: look them up first."))

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        return [types.Tool(name=t["name"], description=t["description"], inputSchema=t["schema"],
                           annotations=types.ToolAnnotations(readOnlyHint=t["read_only"], destructiveHint=False,
                                                             openWorldHint=False))
                for t in service.catalogue()]

    # validate_input=False: our pydantic models validate (stricter, with readable messages)
    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
        try:
            service.client = server.request_context.session.client_params.clientInfo.name  # type: ignore[union-attr]
        except Exception:
            pass
        # the REST client is synchronous: run it off the event loop
        text = await asyncio.to_thread(service.call, name, arguments)
        return [types.TextContent(type="text", text=text)]  # McpError -> raised -> isError=true

    return server


def build_service(settings: Settings) -> Service:
    if not settings.api_admin_token:
        raise SystemExit("API_ADMIN_TOKEN is empty: set it in <repo>/.env or in the environment")
    return Service(Backend(settings.api_url, settings.api_admin_token), settings.mcp_actor,
                   ProposalStore(settings.confirm_ttl_seconds))


async def run() -> None:
    server = build_server(build_service(Settings()))
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def main() -> None:
    asyncio.run(run())
