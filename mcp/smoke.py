"""Live check over real stdio against the running API:  .venv/Scripts/python smoke.py
Read-only + propose + cancel: changes nothing."""
import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "confectionery_mcp"])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        init = await s.initialize()
        print("server:", init.serverInfo.name)
        tools = (await s.list_tools()).tools
        print("tools:", len(tools), [t.name for t in tools])
        stock = await s.call_tool("get_stock", {"low_only": True})
        print("get_stock ->", stock.content[0].text[:300].replace("\n", " "))
        orders = json.loads((await s.call_tool("list_orders", {"limit": 1})).content[0].text)
        print("list_orders ->", orders[0]["id"] if orders else "none")
        p = await s.call_tool("update_order_status", {"order_id": 999999, "status": "confirmed"})
        print("bad order ->", p.isError, p.content[0].text[:120])
        sql = await s.call_tool("get_stock", {"sql": "select 1"})
        print("extra arg ->", sql.isError, sql.content[0].text[:120])


asyncio.run(main())
