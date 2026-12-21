import json

import httpx
import pytest
from mcp.shared.memory import create_connected_server_and_client_session as connect

import confectionery_mcp  # noqa: F401  (puts ../agent on sys.path)
from confectionery_agent.backend import Backend
from confectionery_mcp.actions import ProposalStore
from confectionery_mcp.server import build_server
from confectionery_mcp.service import Service


class Shop:
    def __init__(self, audit_ok=True):
        self.calls, self.audit_ok = [], audit_ok

    def handler(self, r: httpx.Request) -> httpx.Response:
        body = json.loads(r.content) if r.content else None
        self.calls.append((r.method, r.url.path, body))
        p = r.url.path
        if p == "/audit-log":
            return httpx.Response(201, json={}) if self.audit_ok else httpx.Response(500, json={"detail": "down"})
        if p == "/reports/stock":
            return httpx.Response(200, json={"raw_materials": [{"name": "Sugar"}], "products": []})
        if p == "/customers":
            return httpx.Response(200, json=[{"id": 1, "name": "Cake Studio (demo)"}])
        if p == "/products":
            return httpx.Response(200, json=[{"id": 10, "sku": "MST-1", "name": "Mastic", "price": "100.00"}])
        if p == "/orders" and r.method == "POST":
            return httpx.Response(201, json={"id": 77, "total": "200.00", "status": "new"})
        return httpx.Response(404, json={"detail": "nope"})

    def writes(self):
        return [c for c in self.calls if c[0] in ("POST", "PATCH", "PUT") and c[1] != "/audit-log"]

    def audits(self):
        return [c[2] for c in self.calls if c[1] == "/audit-log"]


def make(shop, clock=None):
    backend = Backend("http://t", "k", transport=httpx.MockTransport(shop.handler))
    store = ProposalStore(300, clock=clock) if clock else ProposalStore(300)
    return Service(backend, "agent:mcp", store)


ORDER = {"customer": "Cake Studio", "items": [{"sku": "MST-1", "qty": 2}]}


async def test_lists_agent_tools_plus_confirm_and_cancel():
    async with connect(build_server(make(Shop()))) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
    assert {"get_stock", "create_order", "confirm_action", "cancel_action"} <= set(tools)
    assert tools["get_stock"].annotations.readOnlyHint is True
    assert tools["create_order"].annotations.readOnlyHint is False


async def test_read_tool_runs_and_is_audited():
    shop = Shop()
    async with connect(build_server(make(shop))) as c:
        r = await c.call_tool("get_stock", {"low_only": True})
    assert not r.isError and "Sugar" in r.content[0].text
    a = shop.audits()[0]
    assert a["actor"] == "agent:mcp" and a["action"] == "mcp.read.get_stock"


async def test_write_proposes_then_executes_only_on_confirm():
    shop = Shop()
    async with connect(build_server(make(shop))) as c:
        r = await c.call_tool("create_order", ORDER)
        data = json.loads(r.content[0].text)
        assert data["executed"] is False and "Разом: 200.00" in data["summary"]
        assert shop.writes() == []  # nothing written yet
        r2 = await c.call_tool("confirm_action", {"token": data["token"]})
        assert json.loads(r2.content[0].text)["status"] == "executed"
    assert shop.writes() == [("POST", "/orders", {"customer_id": 1, "source": "agent", "items": [{"product_id": 10, "qty": "2"}], "note": None})]
    actions = [a["action"] for a in shop.audits()]
    assert actions == ["mcp.propose.create_order", "mcp.write.create_order"]
    assert shop.audits()[-1]["confirmed"] is True


async def test_token_is_single_use():
    shop = Shop()
    async with connect(build_server(make(shop))) as c:
        tok = json.loads((await c.call_tool("create_order", ORDER)).content[0].text)["token"]
        await c.call_tool("confirm_action", {"token": tok})
        again = await c.call_tool("confirm_action", {"token": tok})
    assert again.isError and len(shop.writes()) == 1


async def test_cancel_drops_the_action():
    shop = Shop()
    async with connect(build_server(make(shop))) as c:
        tok = json.loads((await c.call_tool("create_order", ORDER)).content[0].text)["token"]
        r = await c.call_tool("cancel_action", {"token": tok})
        again = await c.call_tool("confirm_action", {"token": tok})
    assert json.loads(r.content[0].text)["status"] == "cancelled" and again.isError and shop.writes() == []
    assert shop.audits()[-1]["confirmed"] is False


async def test_token_expires():
    t = [0.0]
    shop = Shop()
    svc = make(shop, clock=lambda: t[0])
    tok = json.loads(svc.call("create_order", ORDER))["token"]
    t[0] = 301
    with pytest.raises(Exception, match="expired"):
        svc.call("confirm_action", {"token": tok})
    assert shop.writes() == []


async def test_invalid_arguments_and_unknown_tool_are_errors():
    shop = Shop()
    async with connect(build_server(make(shop))) as c:
        bad = await c.call_tool("create_order", {"customer": "x", "items": [{"sku": "A; DROP TABLE", "qty": 1}]})
        neg = await c.call_tool("create_order", {"customer": "x", "items": [{"sku": "MST-1", "qty": -5}]})
        extra = await c.call_tool("get_stock", {"sql": "select 1"})
        unknown = await c.call_tool("run_sql", {})
    assert all(r.isError for r in (bad, neg, extra, unknown)) and shop.writes() == []


async def test_refuses_to_act_when_audit_log_is_down():
    shop = Shop(audit_ok=False)
    async with connect(build_server(make(shop))) as c:
        r = await c.call_tool("get_stock", {})
    assert r.isError and "Audit" in r.content[0].text
