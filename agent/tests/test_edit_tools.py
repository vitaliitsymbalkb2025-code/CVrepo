import json

import httpx
import pytest

from confectionery_agent.backend import Backend
from confectionery_agent.config import Settings
from confectionery_agent.core import Agent
from conftest import ScriptedLLM, call, msg


class Shop:
    def __init__(self):
        self.calls = []

    def handler(self, r: httpx.Request) -> httpx.Response:
        body = json.loads(r.content) if r.content else None
        self.calls.append((r.method, r.url.path, body))
        p = r.url.path
        if p == "/raw-materials":
            return httpx.Response(200, json=[{"id": 1, "name": "Sugar (fine)", "stock_qty": "100.000", "min_stock": "30.000", "unit_price": "28.00"}])
        if p == "/products":
            return httpx.Response(200, json=[{"id": 10, "sku": "MST-1", "name": "Mastic", "price": "100.00", "stock_qty": "5.000"}])
        if p == "/batches/3":
            return httpx.Response(200, json={"id": 3, "status": "planned", "product_id": 10, "qty": "5"})
        if p.endswith("/adjust"):
            return httpx.Response(200, json={"stock_qty": "90.000"})
        if p == "/batches" and r.method == "POST":
            return httpx.Response(201, json={"id": 9})
        if p == "/audit-log":
            return httpx.Response(201, json={})
        return httpx.Response(200, json={"id": 1, "status": "done"})

    def writes(self):
        return [c for c in self.calls if c[0] in ("POST", "PATCH") and c[1] != "/audit-log"]


@pytest.fixture
def shop():
    return Shop()


def agent_for(shop, script):
    b = Backend("http://t", "k", transport=httpx.MockTransport(shop.handler))
    return Agent(ScriptedLLM(script), b, Settings(), actor="agent:test")


def test_adjust_stock_waits_for_confirmation_then_writes(shop):
    a = agent_for(shop, [msg(calls=[call("adjust_stock", {"kind": "raw_material", "item": "sugar", "delta": -10, "reason": "write_off"})]), msg("ok")])
    r = a.ask("спиши 10 кг цукру")
    assert "100.000 → 90.000" in r.pending[0].summary and shop.writes() == []
    a.resolve(True)
    assert shop.writes() == [("POST", "/raw-materials/1/adjust", {"delta": "-10", "reason": "write_off"})]


def test_adjust_below_zero_is_refused_before_confirmation(shop):
    a = agent_for(shop, [msg(calls=[call("adjust_stock", {"kind": "product", "item": "MST-1", "delta": -50})]), msg("не можна")])
    r = a.ask("x")
    assert not r.pending and shop.writes() == []


def test_update_price_and_min_stock(shop):
    a = agent_for(shop, [msg(calls=[call("update_item", {"kind": "raw_material", "item": "Sugar", "price": 30, "min_stock": 50})]), msg("ok")])
    a.ask("x")
    a.resolve(True)
    assert shop.writes() == [("PATCH", "/raw-materials/1", {"unit_price": "30", "min_stock": "50"})]


def test_min_stock_for_product_rejected(shop):
    a = agent_for(shop, [msg(calls=[call("update_item", {"kind": "product", "item": "MST-1", "min_stock": 5})]), msg("no")])
    assert not a.ask("x").pending


def test_create_batch_and_status(shop):
    a = agent_for(shop, [msg(calls=[call("create_batch", {"sku": "mst-1", "qty": 5, "planned_date": "2026-12-30"})]), msg("ok"),
                         msg(calls=[call("update_batch_status", {"batch_id": 3, "status": "done"})]), msg("ok")])
    a.ask("x")
    a.resolve(True)
    a.ask("y")
    assert "сировину буде списано" in a.pending[0].summary
    a.resolve(True)
    assert shop.writes() == [("POST", "/batches", {"product_id": 10, "qty": "5", "planned_date": "2026-12-30"}),
                             ("POST", "/batches/3/status", {"status": "done"})]


def test_bad_date_and_extra_args_rejected(shop):
    a = agent_for(shop, [msg(calls=[call("create_batch", {"sku": "MST-1", "qty": 5, "planned_date": "tomorrow"})]), msg("no")])
    assert not a.ask("x").pending and shop.writes() == []
