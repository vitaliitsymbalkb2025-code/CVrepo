"""The ONLY things the agent can do. No SQL, no free-form HTTP: a fixed list of validated functions.

Each tool = JSON schema for the LLM + a pydantic model that re-validates the arguments in code
(never trust model output) + a handler. Tools that change data do not run directly: `prepare`
validates and returns a Prepared action, which runs only after the user says "Так".
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field

from .backend import Backend, BackendError

Qty = Annotated[Decimal, Field(gt=0, le=1_000_000, max_digits=12, decimal_places=3)]
Sku = Annotated[str, Field(min_length=1, max_length=30, pattern=r"^[A-Za-z0-9-]+$")]
OrderStatus = Literal["new", "confirmed", "in_production", "shipped", "delivered", "cancelled"]


class ToolError(Exception):
    """Bad arguments or business refusal. Text goes back to the model so it can correct itself."""


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Line(Args):
    sku: Sku
    qty: Qty


class GetStock(Args):
    query: Annotated[str, Field(max_length=60)] | None = None
    low_only: bool = False


class ListOrders(Args):
    status: OrderStatus | None = None
    limit: Annotated[int, Field(ge=1, le=50)] = 20


class CheckFeasibility(Args):
    order_id: Annotated[int, Field(gt=0)] | None = None
    items: Annotated[list[Line], Field(min_length=1, max_length=50)] | None = None


class SuggestPurchases(Args):
    pass


class PlanProduction(Args):
    days: Annotated[int, Field(ge=1, le=31)] = 7
    create_batches: bool = False


class SalesReport(Args):
    days: Annotated[int, Field(ge=1, le=366)] = 30


class CreateOrder(Args):
    customer: Annotated[str, Field(min_length=1, max_length=160)]
    items: Annotated[list[Line], Field(min_length=1, max_length=50)]
    note: Annotated[str, Field(max_length=500)] | None = None


class UpdateOrderStatus(Args):
    order_id: Annotated[int, Field(gt=0)]
    status: OrderStatus


@dataclass
class Prepared:
    """A validated write action waiting for the user's Так/Ні."""

    summary: str  # human-readable, shown to the user before confirming
    execute: Callable[[], Any]


@dataclass
class Tool:
    name: str
    description: str
    model: type[Args]
    schema: dict  # JSON schema "properties"/"required" for the LLM
    run: Callable[[Backend, Args], Any] | None = None  # read-only tools
    prepare: Callable[[Backend, Args], Prepared] | None = None  # writing tools

    def writes(self, args: Args) -> bool:
        if self.name == "plan_production":
            return bool(args.create_batches)  # type: ignore[attr-defined]
        return self.prepare is not None

    def openai_spec(self) -> dict:
        return {"type": "function", "function": {"name": self.name, "description": self.description, "parameters": self.schema}}


def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or []}


_LINES = {
    "type": "array",
    "items": _obj({"sku": {"type": "string", "description": "Product SKU, e.g. MST-WHT-1K"},
                   "qty": {"type": "number", "description": "Quantity, > 0"}}, ["sku", "qty"]),
}
_STATUS = {"type": "string", "enum": ["new", "confirmed", "in_production", "shipped", "delivered", "cancelled"]}


# ---------------- read-only handlers ----------------
def _get_stock(b: Backend, a: GetStock) -> Any:
    return b.get("/reports/stock", query=a.query, low_only=str(a.low_only).lower())


def _list_orders(b: Backend, a: ListOrders) -> Any:
    orders = b.get("/orders", status=a.status, limit=a.limit)
    names = {c["id"]: c["name"] for c in b.get("/customers", limit=200)}
    skus = {p["id"]: p["sku"] for p in b.get("/products", limit=200)}
    return [
        {"id": o["id"], "customer": names.get(o["customer_id"], "?"), "status": o["status"], "source": o["source"],
         "total": o["total"], "created": o["created_at"][:10], "note": o["note"],
         "items": [{"sku": skus.get(i["product_id"], "?"), "qty": i["qty"]} for i in o["items"]]}
        for o in orders
    ]


def _feasibility(b: Backend, a: CheckFeasibility) -> Any:
    if (a.order_id is None) == (a.items is None):
        raise ToolError("Provide exactly one of: order_id or items")
    if a.order_id is not None:
        return b.get(f"/reports/feasibility/order/{a.order_id}")
    return b.post("/reports/feasibility", {"items": [{"product": i.sku, "qty": str(i.qty)} for i in a.items or []]})


def _suggest(b: Backend, a: SuggestPurchases) -> Any:
    return b.get("/reports/purchase-suggestions")


def _sales(b: Backend, a: SalesReport) -> Any:
    return b.get("/reports/sales", days=a.days)


def _plan(b: Backend, a: PlanProduction) -> Any:
    return b.get("/reports/production-plan", days=a.days)


# ---------------- writing tools: validate now, execute after confirmation ----------------
def _resolve_customer(b: Backend, text: str) -> dict:
    customers = b.get("/customers", limit=200)
    if text.isdigit():
        hit = [c for c in customers if c["id"] == int(text)]
    else:
        low = text.lower()
        hit = [c for c in customers if c["name"].lower() == low] or [c for c in customers if low in c["name"].lower()]
    if len(hit) == 1:
        return hit[0]
    if not hit:
        raise ToolError(f"Customer '{text}' not found. Known customers: " + ", ".join(c["name"] for c in customers[:20]))
    raise ToolError("Ambiguous customer, candidates: " + ", ".join(c["name"] for c in hit[:10]))


def _prepare_order(b: Backend, a: CreateOrder) -> Prepared:
    customer = _resolve_customer(b, a.customer)
    products = {p["sku"]: p for p in b.get("/products", limit=200)}
    items, lines, total = [], [], Decimal(0)
    for line in a.items:
        p = products.get(line.sku.upper())
        if p is None:
            raise ToolError(f"Unknown SKU '{line.sku}'")
        items.append({"product_id": p["id"], "qty": str(line.qty)})
        total += line.qty * Decimal(p["price"])
        lines.append(f"  - {p['sku']} {p['name']}: {line.qty} x {p['price']}")
    if len({i["product_id"] for i in items}) != len(items):
        raise ToolError("Each SKU may appear only once")
    summary = f"Створити замовлення для «{customer['name']}»:\n" + "\n".join(lines) + f"\n  Разом: {total:.2f}"
    body = {"customer_id": customer["id"], "source": "agent", "items": items, "note": a.note}
    return Prepared(summary, lambda: b.post("/orders", body))


def _prepare_status(b: Backend, a: UpdateOrderStatus) -> Prepared:
    order = b.get(f"/orders/{a.order_id}")
    customer = b.get(f"/customers/{order['customer_id']}")
    summary = (f"Змінити статус замовлення #{order['id']} («{customer['name']}», сума {order['total']}): "
               f"{order['status']} → {a.status}")
    if a.status == "shipped":
        summary += "\n  Увага: відвантаження спише готову продукцію зі складу."
    return Prepared(summary, lambda: b.post(f"/orders/{a.order_id}/status", {"status": a.status}))


def _prepare_batches(b: Backend, a: PlanProduction) -> Prepared:
    plan = b.get("/reports/production-plan", days=a.days)
    if not plan["batches"]:
        raise ToolError("Nothing to produce: the plan has no batches (see cannot_cover in plan_production without create_batches)")
    lines = [f"  - {x['sku']} x {x['qty']} на {x['planned_date']}" for x in plan["batches"]]

    def run() -> list:
        return [b.post("/batches", {"product_id": x["product_id"], "qty": x["qty"], "planned_date": x["planned_date"]})
                for x in plan["batches"]]

    return Prepared("Створити партії виробництва (статус planned, сировина не списується до завершення):\n" + "\n".join(lines), run)


def _plan_entry(b: Backend, a: PlanProduction) -> Any:
    return _plan(b, a)


TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool("get_stock", "Current stock of raw materials and finished products. Optional text filter; low_only shows only "
         "raw materials below minimum and products out of stock.", GetStock,
         _obj({"query": {"type": "string", "description": "Filter by name/SKU/line"},
               "low_only": {"type": "boolean"}}), run=_get_stock),
    Tool("list_orders", "List orders (newest first) with customer, status, total and items. Use it to find order ids.",
         ListOrders, _obj({"status": _STATUS, "limit": {"type": "integer"}}), run=_list_orders),
    Tool("check_order_feasibility", "Check whether finished stock + raw materials (by recipes) are enough for an existing "
         "order (order_id) OR for a hypothetical list of items. Gives exact shortages.", CheckFeasibility,
         _obj({"order_id": {"type": "integer"}, "items": _LINES}), run=_feasibility),
    Tool("suggest_purchases", "What raw materials to buy, how much and from whom, considering minimum stocks, open orders "
         "and purchases already on the way. Read-only: it does not create purchase requests.", SuggestPurchases,
         _obj({}), run=_suggest),
    Tool("plan_production", "Production plan for the week: which batches to make to cover open orders given raw "
         "materials. create_batches=false only shows the plan; create_batches=true creates the batches (needs user confirmation).",
         PlanProduction, _obj({"days": {"type": "integer"}, "create_batches": {"type": "boolean"}}), run=_plan_entry,
         prepare=_prepare_batches),
    Tool("sales_report", "Sales summary for the last N days: orders, revenue, pipeline, by source/line, top products.",
         SalesReport, _obj({"days": {"type": "integer"}}), run=_sales),
    Tool("create_order", "Create a NEW order for an existing customer (name or id) with SKUs and quantities. "
         "Changes data: the user must confirm.", CreateOrder,
         _obj({"customer": {"type": "string", "description": "Customer name (or id)"}, "items": _LINES,
               "note": {"type": "string"}}, ["customer", "items"]), prepare=_prepare_order),
    Tool("update_order_status", "Move an order to a new status (new→confirmed→in_production→shipped→delivered, or "
         "cancelled). Changes data: the user must confirm.", UpdateOrderStatus,
         _obj({"order_id": {"type": "integer"}, "status": _STATUS}, ["order_id", "status"]), prepare=_prepare_status),
]}


def specs() -> list[dict]:
    return [t.openai_spec() for t in TOOLS.values()]


def parse_args(tool: Tool, raw: str | dict) -> Args:
    import json

    from pydantic import ValidationError

    try:
        data = json.loads(raw) if isinstance(raw, str) and raw.strip() else (raw or {})
        if not isinstance(data, dict):
            raise ValueError("arguments must be a JSON object")
        return tool.model.model_validate(data)
    except (ValueError, ValidationError) as e:
        msg = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()) if isinstance(e, ValidationError) else str(e)
        raise ToolError(f"Invalid arguments: {msg}") from e


__all__ = ["TOOLS", "Tool", "ToolError", "Prepared", "BackendError", "specs", "parse_args"]
