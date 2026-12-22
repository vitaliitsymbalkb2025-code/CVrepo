"""Business rules. Routers stay thin; every stock change goes through change_stock()."""
from datetime import UTC, datetime, timedelta
from decimal import ROUND_CEILING, Decimal
from typing import Any, TypeVar

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    BatchStatus,
    Order,
    OrderStatus,
    Payment,
    Product,
    ProductionBatch,
    PurchaseRequest,
    PurchaseStatus,
    RawMaterial,
    StockMovement,
)

T = TypeVar("T")


class DomainError(Exception):
    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFound(DomainError):
    status_code = 404


class Conflict(DomainError):
    status_code = 409


class Invalid(DomainError):
    status_code = 422


def _n(x: Decimal) -> str:
    """12.500 -> '12.5' for human-readable messages."""
    return format(x.normalize(), "f")


def get_or_404(session: Session, model: type[T], obj_id: int, *, lock: bool = False) -> T:
    """Load by id. lock=True takes a row lock (SELECT ... FOR UPDATE) to avoid races on stock."""
    obj = session.get(model, obj_id, with_for_update=lock)
    if obj is None:
        raise NotFound(f"{model.__name__} {obj_id} not found")
    return obj


def apply_patch(obj: object, data: dict[str, Any], nullable: set[str] = frozenset()) -> None:
    for key, value in data.items():
        if value is None and key not in nullable:
            raise Invalid(f"Field '{key}' cannot be null")
        setattr(obj, key, value)


def audit(session: Session, action: str, payload: dict[str, Any] | None = None, actor: str = "api") -> None:
    session.add(AuditLog(actor=actor, action=action, payload=jsonable_encoder(payload) if payload else None))


def change_stock(session: Session, target: RawMaterial | Product, delta: Decimal, reason: str, ref: str | None) -> None:
    """The ONLY place where stock_qty changes. Never goes below zero; always writes the journal."""
    new_qty = target.stock_qty + delta
    if new_qty < 0:
        raise Conflict(f"Not enough stock of '{target.name}': have {target.stock_qty}, need {-delta}")
    target.stock_qty = new_qty
    is_raw = isinstance(target, RawMaterial)
    session.add(
        StockMovement(
            raw_material_id=target.id if is_raw else None,
            product_id=None if is_raw else target.id,
            delta=delta,
            reason=reason,
            ref=ref,
        )
    )


def adjust_stock(session: Session, target: RawMaterial | Product, body) -> Decimal:
    """Manual stock correction. Returns the applied delta (0 = nothing to do). Caller holds the row lock."""
    if body.set_qty is not None:
        if target.stock_qty != body.expected_qty:
            raise Conflict(
                f"Залишок «{target.name}» змінився, поки ви редагували: тепер {_n(target.stock_qty)}, "
                f"а ви бачили {_n(body.expected_qty)}. Оновіть сторінку й повторіть."
            )
        delta = body.set_qty - target.stock_qty
    else:
        delta = body.delta
    if delta != 0:
        change_stock(session, target, delta, body.reason, "api:adjust")  # the journal always stores the difference
    return delta


def _check_transition(flow: dict, current, new) -> None:
    if new not in flow[current]:
        raise Conflict(f"Cannot change status from '{current.value}' to '{new.value}'")


ORDER_FLOW = {
    OrderStatus.new: {OrderStatus.confirmed, OrderStatus.cancelled},
    OrderStatus.confirmed: {OrderStatus.in_production, OrderStatus.cancelled},
    OrderStatus.in_production: {OrderStatus.shipped, OrderStatus.cancelled},
    OrderStatus.shipped: {OrderStatus.delivered},
    OrderStatus.delivered: set(),
    OrderStatus.cancelled: set(),
}

BATCH_FLOW = {
    BatchStatus.planned: {BatchStatus.in_progress, BatchStatus.cancelled},
    BatchStatus.in_progress: {BatchStatus.done, BatchStatus.cancelled},
    BatchStatus.done: set(),
    BatchStatus.cancelled: set(),
}

PURCHASE_FLOW = {
    PurchaseStatus.draft: {PurchaseStatus.sent, PurchaseStatus.cancelled},
    PurchaseStatus.sent: {PurchaseStatus.received, PurchaseStatus.cancelled},
    PurchaseStatus.received: set(),
    PurchaseStatus.cancelled: set(),
}


def change_order_status(session: Session, order_id: int, new: OrderStatus) -> Order:
    order = get_or_404(session, Order, order_id, lock=True)
    old = order.status
    _check_transition(ORDER_FLOW, old, new)
    if new == OrderStatus.shipped:
        # sorted by id: consistent lock order prevents deadlocks between concurrent orders
        for item in sorted(order.items, key=lambda i: i.product_id):
            product = get_or_404(session, Product, item.product_id, lock=True)
            if product.stock_qty < item.qty:
                raise Conflict(
                    f"Недостатньо на складі «{product.name}»: є {_n(product.stock_qty)}, потрібно {_n(item.qty)}. "
                    "Створіть партію у розділі «Виробництво» або виправте залишок на «Складі»."
                )
            change_stock(session, product, -item.qty, "sale", f"order:{order.id}")
    if new == OrderStatus.cancelled:
        # money taken for an order that will not be fulfilled must not be forgotten: flag it for a refund
        paid = [p for p in order.payments if p.status == "paid"]
        for payment in paid:
            payment.status = "refund_needed"
        if paid:
            audit(session, "order.cancelled_paid", {"order_id": order.id, "refund": str(sum(p.amount for p in paid))})
    order.status = new
    audit(session, "order.status", {"order_id": order.id, "from": old, "to": new})
    return order


def expire_unpaid_orders(session: Session, ttl_minutes: int) -> int:
    """Cancel website orders that were never paid within the TTL, releasing their reservation.

    Without this, anyone could place orders and never pay, keeping stock "reserved" forever. Runs lazily
    (when the catalog is read or an order is placed), so no background worker is needed.
    Returns how many orders were cancelled.
    """
    cutoff = datetime.now(UTC) - timedelta(minutes=ttl_minutes)
    stale = session.scalars(
        select(Order)
        .where(Order.source == "website", Order.status == OrderStatus.new, Order.created_at < cutoff)
        .where(~Order.payments.any(Payment.status == "paid"))
    ).all()
    for order in stale:
        change_order_status(session, order.id, OrderStatus.cancelled)
        audit(session, "order.expired", {"order_id": order.id, "ttl_minutes": ttl_minutes}, actor="system")
    if stale:
        session.commit()
    return len(stale)


def change_batch_status(session: Session, batch_id: int, new: BatchStatus) -> ProductionBatch:
    batch = get_or_404(session, ProductionBatch, batch_id, lock=True)
    old = batch.status
    _check_transition(BATCH_FLOW, old, new)
    if new == BatchStatus.done:
        product = get_or_404(session, Product, batch.product_id, lock=True)
        if not product.recipe:
            raise Conflict(f"Product '{product.sku}' has no recipe")
        ref = f"batch:{batch.id}"
        for item in sorted(product.recipe, key=lambda r: r.raw_material_id):
            # round UP: never under-consume raw material
            need = (item.qty_per_unit * batch.qty).quantize(Decimal("0.001"), rounding=ROUND_CEILING)
            material = get_or_404(session, RawMaterial, item.raw_material_id, lock=True)
            if material.stock_qty < need:
                raise Conflict(
                    f"Недостатньо сировини «{material.name}»: є {_n(material.stock_qty)}, потрібно {_n(need)} {material.unit}. "
                    "Поповніть склад або зменште партію."
                )
            change_stock(session, material, -need, "production_use", ref)
        change_stock(session, product, batch.qty, "production_output", ref)
        batch.finished_at = datetime.now(UTC)
    batch.status = new
    audit(session, "batch.status", {"batch_id": batch.id, "from": old, "to": new})
    return batch


def change_purchase_status(session: Session, purchase_id: int, new: PurchaseStatus) -> PurchaseRequest:
    purchase = get_or_404(session, PurchaseRequest, purchase_id, lock=True)
    old = purchase.status
    _check_transition(PURCHASE_FLOW, old, new)
    if new == PurchaseStatus.received:
        material = get_or_404(session, RawMaterial, purchase.raw_material_id, lock=True)
        change_stock(session, material, purchase.qty, "purchase", f"purchase:{purchase.id}")
    purchase.status = new
    audit(session, "purchase.status", {"purchase_id": purchase.id, "from": old, "to": new})
    return purchase
