"""Customers and orders."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy import select

from app.deps import Limit, Offset, SessionDep
from app.models import Customer, Order, OrderItem, OrderStatus, Product
from app.schemas import (
    CustomerCreate,
    CustomerOut,
    CustomerUpdate,
    OrderCreate,
    OrderOut,
    OrderStatusChange,
)
from app.security import require_api_key
from app.services import Conflict, apply_patch, audit, change_order_status, get_or_404
from app.shipping import ensure_ttn

router = APIRouter(dependencies=[Depends(require_api_key)])


# ---------------- customers ----------------
@router.get("/customers", response_model=list[CustomerOut], tags=["customers"])
def list_customers(session: SessionDep, limit: Limit = 50, offset: Offset = 0):
    return session.scalars(select(Customer).order_by(Customer.id).limit(limit).offset(offset)).all()


@router.post("/customers", response_model=CustomerOut, status_code=201, tags=["customers"])
def create_customer(body: CustomerCreate, session: SessionDep):
    obj = Customer(**body.model_dump())
    session.add(obj)
    session.flush()
    audit(session, "customer.create", {"id": obj.id, "type": obj.type})
    session.commit()
    return obj


@router.get("/customers/{customer_id}", response_model=CustomerOut, tags=["customers"])
def get_customer(customer_id: int, session: SessionDep):
    return get_or_404(session, Customer, customer_id)


@router.patch("/customers/{customer_id}", response_model=CustomerOut, tags=["customers"])
def update_customer(customer_id: int, body: CustomerUpdate, session: SessionDep):
    obj = get_or_404(session, Customer, customer_id)
    apply_patch(obj, body.model_dump(exclude_unset=True), nullable={"email", "phone", "city"})
    audit(session, "customer.update", {"id": obj.id})
    session.commit()
    return obj


@router.delete("/customers/{customer_id}", status_code=204, tags=["customers"])
def delete_customer(customer_id: int, session: SessionDep):
    obj = get_or_404(session, Customer, customer_id)
    session.delete(obj)
    audit(session, "customer.delete", {"id": customer_id})
    session.commit()
    return Response(status_code=204)


# ---------------- orders ----------------
@router.get("/orders", response_model=list[OrderOut], tags=["orders"])
def list_orders(
    session: SessionDep,
    status: OrderStatus | None = None,
    customer_id: int | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    stmt = select(Order).order_by(Order.id.desc())
    if status:
        stmt = stmt.where(Order.status == status)
    if customer_id:
        stmt = stmt.where(Order.customer_id == customer_id)
    return session.scalars(stmt.limit(limit).offset(offset)).all()


@router.post("/orders", response_model=OrderOut, status_code=201, tags=["orders"])
def create_order(body: OrderCreate, session: SessionDep):
    get_or_404(session, Customer, body.customer_id)
    order = Order(customer_id=body.customer_id, source=body.source, note=body.note, status=OrderStatus.new)
    for item in body.items:
        product = get_or_404(session, Product, item.product_id)
        # price is copied now, so later price changes do not rewrite history
        order.items.append(OrderItem(product_id=product.id, qty=item.qty, unit_price=product.price))
    session.add(order)
    session.flush()
    audit(session, "order.create", {"id": order.id, "source": body.source, "items": len(body.items)})
    session.commit()
    session.refresh(order)
    return order


@router.get("/orders/{order_id}", response_model=OrderOut, tags=["orders"])
def get_order(order_id: int, session: SessionDep):
    return get_or_404(session, Order, order_id)


@router.post("/orders/{order_id}/status", response_model=OrderOut, tags=["orders"])
def set_order_status(order_id: int, body: OrderStatusChange, session: SessionDep):
    order = change_order_status(session, order_id, body.status)
    if body.status == OrderStatus.shipped:
        ensure_ttn(session, order)  # website orders get a Nova Poshta waybill automatically
    session.commit()
    return order


@router.post("/orders/{order_id}/shipment/ttn", tags=["orders"])
def create_ttn(order_id: int, session: SessionDep):
    """Retry waybill creation (e.g. after a Nova Poshta outage during shipping)."""
    order = get_or_404(session, Order, order_id)
    if order.shipment is None:
        raise Conflict("This order has no delivery data (not a website order)")
    if order.status not in (OrderStatus.shipped, OrderStatus.delivered):
        raise Conflict("A waybill is created only for shipped orders")
    ttn = ensure_ttn(session, order)
    session.commit()
    if ttn is None:
        raise Conflict("Could not create the waybill, see the audit log")
    return {"order_id": order.id, "ttn": ttn}
