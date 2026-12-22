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


BatchStatus = Literal["planned", "in_progress", "done", "cancelled"]
Money = Annotated[Decimal, Field(ge=0, le=10_000_000, max_digits=12, decimal_places=2)]
QtyNonNeg = Annotated[Decimal, Field(ge=0, le=1_000_000, max_digits=12, decimal_places=3)]


class ListBatches(Args):
    status: BatchStatus | None = None
    limit: Annotated[int, Field(ge=1, le=50)] = 20


class AdjustStock(Args):
    kind: Literal["raw_material", "product"]
    item: Annotated[str, Field(min_length=1, max_length=160, description="raw material name, or product SKU")]
    delta: Annotated[Decimal, Field(ge=-1_000_000, le=1_000_000, max_digits=12, decimal_places=3)]
    reason: Literal["adjustment", "write_off", "purchase"] = "adjustment"


class UpdateItem(Args):
    kind: Literal["raw_material", "product"]
    item: Annotated[str, Field(min_length=1, max_length=160)]
    price: Money | None = None
    min_stock: QtyNonNeg | None = None  # raw materials only


class CreateBatch(Args):
    sku: Sku
    qty: Qty
    planned_date: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")] | None = None


class UpdateBatchStatus(Args):
    batch_id: Annotated[int, Field(gt=0)]
    status: BatchStatus


class CreateRawMaterial(Args):
    name: Annotated[str, Field(min_length=1, max_length=120)]
    unit: Annotated[str, Field(min_length=1, max_length=10)] = "kg"
    unit_price: Money
    min_stock: QtyNonNeg = Decimal(0)
    stock_qty: QtyNonNeg = Decimal(0)


class RecipeLine(Args):
    material: Annotated[str, Field(min_length=1, max_length=120, description="raw material name")]
    qty_per_unit: Annotated[Decimal, Field(gt=0, le=1000, max_digits=12, decimal_places=4)]


class CreateProduct(Args):
    sku: Annotated[str, Field(min_length=1, max_length=30, pattern=r"^[A-Za-z0-9][A-Za-z0-9-]*$")]
    line: Annotated[str, Field(min_length=1, max_length=60)]
    name: Annotated[str, Field(min_length=1, max_length=160)]
    unit: Annotated[str, Field(min_length=1, max_length=10)] = "pcs"
    price: Money
    recipe: Annotated[list[RecipeLine], Field(max_length=30)] = []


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
_BATCH_STATUS = {"type": "string", "enum": ["planned", "in_progress", "done", "cancelled"]}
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
        free = Decimal(p["available_qty"]) if "available_qty" in p else None
        hint = "" if free is None or free >= line.qty else f" (вільно {free:f}: решту треба виготовити)"
        lines.append(f"  - {p['sku']} {p['name']}: {line.qty} x {p['price']}{hint}")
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
        for it in order["items"]:
            stock = Decimal(b.get(f"/products/{it['product_id']}")["stock_qty"])
            if stock < Decimal(it["qty"]):
                raise ToolError(f"Не можна відвантажити: на складі {stock:f}, потрібно {it['qty']} (product_id {it['product_id']}). "
                                "Спочатку створіть партію виробництва або виправте залишок.")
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


def _list_batches(b: Backend, a: ListBatches) -> Any:
    skus = {p["id"]: p["sku"] for p in b.get("/products", limit=200)}
    return [{"id": x["id"], "sku": skus.get(x["product_id"], "?"), "qty": x["qty"], "status": x["status"],
             "planned_date": x["planned_date"]} for x in b.get("/batches", status=a.status, limit=a.limit)]


def _find_item(b: Backend, kind: str, text: str) -> dict:
    if kind == "product":
        hit = [p for p in b.get("/products", limit=200) if p["sku"].lower() == text.lower()]
        if not hit:
            raise ToolError(f"Unknown SKU '{text}'")
        return hit[0]
    items = b.get("/raw-materials", limit=200)
    low = text.lower()
    hit = [m for m in items if m["name"].lower() == low] or [m for m in items if low in m["name"].lower()]
    if len(hit) == 1:
        return hit[0]
    if not hit:
        raise ToolError(f"Raw material '{text}' not found. Known: " + ", ".join(m["name"] for m in items))
    raise ToolError("Ambiguous raw material, candidates: " + ", ".join(m["name"] for m in hit))


def _label(kind: str, it: dict) -> str:
    return it["sku"] if kind == "product" else it["name"]


def _prepare_adjust(b: Backend, a: AdjustStock) -> Prepared:
    if a.delta == 0:
        raise ToolError("delta must not be zero")
    it = _find_item(b, a.kind, a.item)
    new = Decimal(it["stock_qty"]) + a.delta
    if new < 0:
        raise ToolError(f"Not enough stock: have {it['stock_qty']}, change {a.delta}")
    path = ("/products/" if a.kind == "product" else "/raw-materials/") + f"{it['id']}/adjust"
    summary = (f"Змінити залишок «{_label(a.kind, it)}»: {it['stock_qty']} → {new} ({a.delta:+}), причина: {a.reason}")
    return Prepared(summary, lambda: b.post(path, {"delta": str(a.delta), "reason": a.reason}))


def _prepare_update(b: Backend, a: UpdateItem) -> Prepared:
    if a.price is None and a.min_stock is None:
        raise ToolError("Nothing to change: give price and/or min_stock")
    it = _find_item(b, a.kind, a.item)
    body: dict = {}
    parts = []
    if a.price is not None:
        body["price" if a.kind == "product" else "unit_price"] = str(a.price)
        old = it["price"] if a.kind == "product" else it["unit_price"]
        parts.append(f"ціна {old} → {a.price}")
    if a.min_stock is not None:
        if a.kind != "raw_material":
            raise ToolError("min_stock exists only for raw materials")
        body["min_stock"] = str(a.min_stock)
        parts.append(f"мін. запас {it['min_stock']} → {a.min_stock}")
    path = ("/products/" if a.kind == "product" else "/raw-materials/") + str(it["id"])
    return Prepared(f"Змінити «{_label(a.kind, it)}»: " + ", ".join(parts), lambda: b.request("PATCH", path, json=body))


def _prepare_new_raw(b: Backend, a: CreateRawMaterial) -> Prepared:
    if any(m["name"].lower() == a.name.lower() for m in b.get("/raw-materials", limit=200)):
        raise ToolError(f"Raw material '{a.name}' already exists")
    body = {"name": a.name, "unit": a.unit, "unit_price": str(a.unit_price), "min_stock": str(a.min_stock),
            "stock_qty": str(a.stock_qty)}
    return Prepared(f"Додати сировину «{a.name}»: ціна {a.unit_price}/{a.unit}, мін. запас {a.min_stock}, "
                    f"початковий залишок {a.stock_qty}", lambda: b.post("/raw-materials", body))


def _prepare_new_product(b: Backend, a: CreateProduct) -> Prepared:
    sku = a.sku.upper()
    if any(p["sku"] == sku for p in b.get("/products", limit=200)):
        raise ToolError(f"SKU '{sku}' already exists")
    recipe, lines = [], []
    for r in a.recipe:
        m = _find_item(b, "raw_material", r.material)
        recipe.append({"raw_material_id": m["id"], "qty_per_unit": str(r.qty_per_unit)})
        lines.append(f"  - {m['name']}: {r.qty_per_unit} {m['unit']} на 1 {a.unit}")
    if len({r["raw_material_id"] for r in recipe}) != len(recipe):
        raise ToolError("Each raw material may appear only once in a recipe")
    body = {"sku": sku, "line": a.line, "name": a.name, "unit": a.unit, "price": str(a.price)}

    def run() -> Any:
        created = b.post("/products", body)
        if recipe:
            created = b.request("PUT", f"/products/{created['id']}/recipe", json=recipe)
        return created

    summary = f"Додати продукт {sku} «{a.name}» ({a.line}), ціна {a.price}"
    if lines:
        summary += "\n  Рецептура:\n" + "\n".join(lines)
    return Prepared(summary, run)


def _prepare_batch(b: Backend, a: CreateBatch) -> Prepared:
    p = _find_item(b, "product", a.sku)
    body = {"product_id": p["id"], "qty": str(a.qty), "planned_date": a.planned_date}
    return Prepared(f"Створити партію: {p['sku']} {p['name']} x {a.qty}, дата {a.planned_date or 'не вказана'} "
                    "(статус planned, сировина не списується до завершення)", lambda: b.post("/batches", body))


def _prepare_batch_status(b: Backend, a: UpdateBatchStatus) -> Prepared:
    x = b.get(f"/batches/{a.batch_id}")
    summary = f"Змінити статус партії #{x['id']}: {x['status']} → {a.status}"
    if a.status == "done":
        summary += "\n  Увага: сировину буде списано за рецептурою, готову продукцію додано на склад."
    return Prepared(summary, lambda: b.post(f"/batches/{a.batch_id}/status", {"status": a.status}))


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
    Tool("list_batches", "List production batches (newest first) with product SKU, quantity, status and date. "
         "Use it to find batch ids.", ListBatches, _obj({"status": _BATCH_STATUS, "limit": {"type": "integer"}}),
         run=_list_batches),
    Tool("adjust_stock", "Change the stock of a raw material (by name) or a product (by SKU) by a signed delta "
         "(+ receive, - write-off). Journaled. Changes data: the user must confirm.", AdjustStock,
         _obj({"kind": {"type": "string", "enum": ["raw_material", "product"]},
               "item": {"type": "string", "description": "Raw material name or product SKU"},
               "delta": {"type": "number", "description": "Signed change, not zero"},
               "reason": {"type": "string", "enum": ["adjustment", "write_off", "purchase"]}}, ["kind", "item", "delta"]),
         prepare=_prepare_adjust),
    Tool("update_item", "Change the price of a product or raw material, or the minimum stock of a raw material. "
         "Changes data: the user must confirm.", UpdateItem,
         _obj({"kind": {"type": "string", "enum": ["raw_material", "product"]},
               "item": {"type": "string", "description": "Raw material name or product SKU"},
               "price": {"type": "number"}, "min_stock": {"type": "number"}}, ["kind", "item"]), prepare=_prepare_update),
    Tool("create_raw_material", "Add a NEW raw material to the stock list (name, unit, price, min stock, optional opening "
         "stock). Changes data: the user must confirm.", CreateRawMaterial,
         _obj({"name": {"type": "string"}, "unit": {"type": "string", "description": "kg, l, pcs"},
               "unit_price": {"type": "number"}, "min_stock": {"type": "number"}, "stock_qty": {"type": "number"}},
              ["name", "unit_price"]), prepare=_prepare_new_raw),
    Tool("create_product", "Add a NEW finished product (SKU, line, name, price) with an optional recipe "
         "(raw material name + quantity per 1 unit). Changes data: the user must confirm.", CreateProduct,
         _obj({"sku": {"type": "string"}, "line": {"type": "string"}, "name": {"type": "string"},
               "unit": {"type": "string"}, "price": {"type": "number"},
               "recipe": {"type": "array", "items": _obj({"material": {"type": "string"},
                                                        "qty_per_unit": {"type": "number"}}, ["material", "qty_per_unit"])}},
              ["sku", "line", "name", "price"]), prepare=_prepare_new_product),
    Tool("create_batch", "Plan ONE production batch for a product SKU (status planned). Changes data: the user must confirm.",
         CreateBatch, _obj({"sku": {"type": "string"}, "qty": {"type": "number"},
                            "planned_date": {"type": "string", "description": "YYYY-MM-DD"}}, ["sku", "qty"]),
         prepare=_prepare_batch),
    Tool("update_batch_status", "Move a batch to planned/in_progress/done/cancelled. 'done' consumes raw materials and "
         "adds finished product. Changes data: the user must confirm.", UpdateBatchStatus,
         _obj({"batch_id": {"type": "integer"}, "status": _BATCH_STATUS}, ["batch_id", "status"]),
         prepare=_prepare_batch_status),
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
