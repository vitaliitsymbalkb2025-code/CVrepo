"""Read-only planning logic used by the agent (and later the admin panel / MCP).

Simplifying assumptions, stated once so they can be explained:
- "open demand" = items of orders in status new / confirmed / in_production (not yet shipped).
- finished-goods stock covers demand first; only the remainder must be produced.
- raw material needed = remainder * recipe quantity per unit.
- purchase requests in status draft / sent count as incoming stock.
"""
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Order,
    OrderStatus,
    Product,
    PurchaseRequest,
    PurchaseStatus,
    RawMaterial,
)
from app.services import Invalid, NotFound

OPEN_STATUSES = (OrderStatus.new, OrderStatus.confirmed, OrderStatus.in_production)
D0 = Decimal(0)


def _q(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.001"), rounding=ROUND_CEILING)


def _num(x: Decimal) -> str:
    """Compact decimal string for LLM / humans: 12.500 -> '12.5'."""
    s = format(x.quantize(Decimal("0.001")), "f").rstrip("0").rstrip(".")
    return s or "0"


def find_product(session: Session, ref: str | int) -> Product:
    """Resolve a product by SKU (case-insensitive) or numeric id."""
    if isinstance(ref, int) or str(ref).isdigit():
        p = session.get(Product, int(ref))
    else:
        p = session.scalar(select(Product).where(Product.sku == str(ref).strip().upper()))
    if p is None:
        raise NotFound(f"Product '{ref}' not found")
    return p


def open_demand(session: Session) -> dict[int, Decimal]:
    """product_id -> total qty in open orders."""
    demand: dict[int, Decimal] = defaultdict(Decimal)
    orders = session.scalars(select(Order).where(Order.status.in_(OPEN_STATUSES))).all()
    for o in orders:
        for it in o.items:
            demand[it.product_id] += it.qty
    return demand


def reserved_ahead(session: Session, before_order_id: int | None = None) -> dict[int, Decimal]:
    """product_id -> qty already promised to open orders (only orders with a lower id when before_order_id is given).

    First come, first served: an earlier order has the first claim on finished stock.
    """
    reserved: dict[int, Decimal] = defaultdict(Decimal)
    stmt = select(Order).where(Order.status.in_(OPEN_STATUSES))
    if before_order_id is not None:
        stmt = stmt.where(Order.id < before_order_id)
    for o in session.scalars(stmt).all():
        for it in o.items:
            reserved[it.product_id] += it.qty
    return reserved


def incoming_raw(session: Session) -> dict[int, Decimal]:
    inc: dict[int, Decimal] = defaultdict(Decimal)
    rows = session.scalars(
        select(PurchaseRequest).where(PurchaseRequest.status.in_((PurchaseStatus.draft, PurchaseStatus.sent)))
    ).all()
    for r in rows:
        inc[r.raw_material_id] += r.qty
    return inc


def stock_report(session: Session, query: str | None = None, low_only: bool = False) -> dict:
    q = (query or "").strip().lower()
    raws = session.scalars(select(RawMaterial).order_by(RawMaterial.name)).all()
    prods = session.scalars(select(Product).order_by(Product.sku)).all()
    raw_out = [
        {"id": r.id, "name": r.name, "unit": r.unit, "stock": _num(r.stock_qty), "min_stock": _num(r.min_stock),
         "below_min": r.stock_qty < r.min_stock}
        for r in raws
        if (not q or q in r.name.lower()) and (not low_only or r.stock_qty < r.min_stock)
    ]
    prod_out = [
        {"id": p.id, "sku": p.sku, "line": p.line, "name": p.name, "stock": _num(p.stock_qty),
         "reserved_for_open_orders": _num(p.reserved_qty), "available": _num(max(p.stock_qty - p.reserved_qty, D0)),
         "to_produce": _num(max(p.reserved_qty - p.stock_qty, D0)), "price": _num(p.price)}
        for p in prods
        if (not q or q in p.name.lower() or q in p.sku.lower() or q in p.line.lower())
        and (not low_only or p.stock_qty - p.reserved_qty <= 0)
    ]
    return {"raw_materials": raw_out, "products": prod_out}


def feasibility(session: Session, items: list[tuple[str | int, Decimal]], ahead_of_order: int | None = None) -> dict:
    """Can we make/ship these items? Finished goods first, then raw materials by recipe.

    Finished stock already promised to other open orders is NOT free: for a hypothetical list that is every open
    order, for an existing order (ahead_of_order) only the earlier ones. Without this, one pallet would be
    "available" to every order at once.
    """
    reserved = reserved_ahead(session, ahead_of_order)
    need_raw: dict[int, Decimal] = defaultdict(Decimal)
    lines = []
    for ref, qty in items:
        p = find_product(session, ref)
        free = max(p.stock_qty - reserved[p.id], D0)
        from_stock = min(free, qty)
        to_make = qty - from_stock
        lines.append({"sku": p.sku, "qty": _num(qty), "free_stock": _num(free), "from_finished_stock": _num(from_stock), "to_produce": _num(to_make),
                      "has_recipe": bool(p.recipe)})
        if to_make > 0:
            if not p.recipe:
                raise Invalid(f"Product '{p.sku}' has no recipe, cannot plan production")
            for r in p.recipe:
                need_raw[r.raw_material_id] += r.qty_per_unit * to_make
    shortages, needs = [], []
    for rid, need in sorted(need_raw.items()):
        m = session.get(RawMaterial, rid)
        needs.append({"material": m.name, "unit": m.unit, "needed": _num(_q(need)), "in_stock": _num(m.stock_qty)})
        if need > m.stock_qty:
            shortages.append({"material": m.name, "unit": m.unit, "missing": _num(_q(need - m.stock_qty))})
    return {"feasible": not shortages, "lines": lines, "raw_needs": needs, "shortages": shortages}


def purchase_suggestions(session: Session) -> dict:
    """Per raw material: stock + incoming must cover (open-order needs + min stock)."""
    demand = open_demand(session)
    need_raw: dict[int, Decimal] = defaultdict(Decimal)
    for pid, qty in demand.items():
        p = session.get(Product, pid)
        to_make = max(D0, qty - p.stock_qty)
        for r in p.recipe:
            need_raw[r.raw_material_id] += r.qty_per_unit * to_make
    incoming = incoming_raw(session)
    out, total = [], D0
    for m in session.scalars(select(RawMaterial).order_by(RawMaterial.name)).all():
        target = need_raw[m.id] + m.min_stock
        have = m.stock_qty + incoming[m.id]
        if have >= target:
            continue
        qty = (target - have).quantize(Decimal("1"), rounding=ROUND_CEILING)  # whole units
        cost = qty * m.unit_price
        total += cost
        out.append({
            "raw_material_id": m.id, "material": m.name, "unit": m.unit, "suggest_qty": _num(qty),
            "supplier": m.supplier.name if m.supplier else None, "est_cost": _num(cost),
            "why": {"stock": _num(m.stock_qty), "incoming": _num(incoming[m.id]),
                    "needed_for_open_orders": _num(_q(need_raw[m.id])), "min_stock": _num(m.min_stock)},
        })
    return {"suggestions": out, "est_total_cost": _num(total)}


def production_plan(session: Session, days: int = 7, start: date | None = None) -> dict:
    """Greedy weekly plan: cover open-order deficits, oldest orders first, limited by raw stock."""
    start = start or date.today()
    order_rank: dict[int, int] = {}
    orders = session.scalars(select(Order).where(Order.status.in_(OPEN_STATUSES)).order_by(Order.created_at, Order.id)).all()
    demand = open_demand(session)
    for o in orders:
        for it in o.items:
            order_rank.setdefault(it.product_id, len(order_rank))
    raw_left = {m.id: m.stock_qty for m in session.scalars(select(RawMaterial)).all()}
    names = {m.id: m.name for m in session.scalars(select(RawMaterial)).all()}
    batches, blocked = [], []
    for pid in sorted(demand, key=lambda x: order_rank[x]):
        p = session.get(Product, pid)
        deficit = max(D0, demand[pid] - p.stock_qty).quantize(Decimal("1"), rounding=ROUND_CEILING)
        if deficit == 0:
            continue
        if not p.recipe:
            blocked.append({"sku": p.sku, "missing_qty": _num(deficit), "limited_by": "no recipe"})
            continue
        can = min(raw_left[r.raw_material_id] / r.qty_per_unit for r in p.recipe)
        make = min(deficit, can.quantize(Decimal("1"), rounding=ROUND_FLOOR))
        if make > 0:
            for r in p.recipe:
                raw_left[r.raw_material_id] -= r.qty_per_unit * make
            batches.append({"product_id": p.id, "sku": p.sku, "name": p.name, "qty": _num(make)})
        if make < deficit:
            limiting = min(p.recipe, key=lambda r: raw_left[r.raw_material_id] / r.qty_per_unit)
            blocked.append({"sku": p.sku, "missing_qty": _num(deficit - make),
                            "limited_by": names[limiting.raw_material_id]})
    # spread batches over working days of the horizon
    workdays = [start + timedelta(d) for d in range(days) if (start + timedelta(d)).weekday() < 5] or [start]
    for i, b in enumerate(batches):
        b["planned_date"] = workdays[i % len(workdays)].isoformat()
    return {"horizon_days": days, "batches": batches, "cannot_cover": blocked}


def sales_report(session: Session, days: int = 30) -> dict:
    from datetime import UTC, datetime

    since = datetime.now(UTC) - timedelta(days=days)
    orders = session.scalars(select(Order).where(Order.created_at >= since)).all()
    by_status: dict[str, int] = defaultdict(int)
    by_source: dict[str, Decimal] = defaultdict(Decimal)
    by_line: dict[str, Decimal] = defaultdict(Decimal)
    top: dict[str, Decimal] = defaultdict(Decimal)
    realized = pipeline = D0
    for o in orders:
        by_status[o.status.value] += 1
        if o.status == OrderStatus.cancelled:
            continue
        total = sum((i.qty * i.unit_price for i in o.items), D0)
        if o.status in (OrderStatus.shipped, OrderStatus.delivered):
            realized += total
        else:
            pipeline += total
        by_source[o.source] += total
        for i in o.items:
            by_line[i.product.line] += i.qty * i.unit_price
            top[i.product.sku] += i.qty
    return {
        "period_days": days, "orders": len(orders), "by_status": dict(by_status),
        "revenue_shipped_or_delivered": _num(realized), "pipeline_value_open": _num(pipeline),
        "revenue_by_source": {k: _num(v) for k, v in by_source.items()},
        "revenue_by_line": {k: _num(v) for k, v in by_line.items()},
        "top_products_by_qty": [{"sku": k, "qty": _num(v)} for k, v in sorted(top.items(), key=lambda kv: -kv[1])[:5]],
    }
