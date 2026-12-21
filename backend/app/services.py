"""Business rules. Routers stay thin; every stock change goes through change_stock()."""
from datetime import UTC, datetime
from decimal import ROUND_CEILING, Decimal
from typing import Any, TypeVar

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    BatchStatus,
    Order,
    OrderStatus,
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
            change_stock(session, product, -item.qty, "sale", f"order:{order.id}")
    order.status = new
    audit(session, "order.status", {"order_id": order.id, "from": old, "to": new})
    return order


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
