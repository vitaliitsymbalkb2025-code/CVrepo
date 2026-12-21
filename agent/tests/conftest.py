import json
from types import SimpleNamespace

import httpx
import pytest

from confectionery_agent.backend import Backend
from confectionery_agent.config import Settings
from confectionery_agent.core import Agent
from confectionery_agent.llm import LLM


class FakeBackend:
    """Records every request; answers a few canned endpoints."""

    def __init__(self):
        self.calls: list[tuple[str, str, object]] = []
        self.customers = [{"id": 1, "name": "Cake Studio (demo)"}, {"id": 2, "name": "Cake Shop (demo)"}]
        self.products = [{"id": 10, "sku": "MST-1", "name": "Mastic", "price": "100.00"}]

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        self.calls.append((request.method, request.url.path, body))
        p = request.url.path
        if p == "/customers":
            return httpx.Response(200, json=self.customers)
        if p == "/products":
            return httpx.Response(200, json=self.products)
        if p == "/orders" and request.method == "POST":
            return httpx.Response(201, json={"id": 77, "total": "200.00", "status": "new"})
        if p == "/orders/5":
            return httpx.Response(200, json={"id": 5, "customer_id": 1, "status": "new", "total": "50.00"})
        if p == "/customers/1":
            return httpx.Response(200, json=self.customers[0])
        if p == "/orders/5/status":
            return httpx.Response(200, json={"id": 5, "status": body["status"]})
        if p == "/audit-log":
            return httpx.Response(201, json={})
        if p == "/reports/stock":
            return httpx.Response(200, json={"raw_materials": [], "products": []})
        return httpx.Response(404, json={"detail": "nope"})

    def audits(self):
        return [c[2] for c in self.calls if c[1] == "/audit-log"]

    def writes(self):
        return [c for c in self.calls if c[0] == "POST" and c[1] != "/audit-log"]


def call(name, args, id="c1"):
    return SimpleNamespace(id=id, function=SimpleNamespace(name=name, arguments=json.dumps(args)))


def msg(content=None, calls=None):
    return SimpleNamespace(content=content, tool_calls=calls)


class ScriptedLLM:
    """Plays back prepared assistant messages; records what it was sent."""

    model = "fake"

    def __init__(self, script):
        self.script = list(script)
        self.seen = []

    def chat(self, messages, tools):
        self.seen.append(messages)
        return self.script.pop(0)


@pytest.fixture
def backend():
    fb = FakeBackend()
    fb.client = Backend("http://test", "tok", transport=httpx.MockTransport(fb.handler))
    return fb


@pytest.fixture
def make_agent(backend):
    def _make(script):
        llm = ScriptedLLM(script)
        return Agent(llm, backend.client, Settings(), actor="agent:test"), llm

    return _make
