"""Public API for the sales site. Separate from the admin routers on purpose:

- no API key and no admin token ever reaches the browser;
- only a few narrow endpoints, every input validated and bounded, writes are rate limited;
- the site's nginx proxies ONLY /api/public/* and the payment webhook, so admin routes are unreachable from outside;
- prices come from the database, never from the client; an order is viewable only with its secret token.
"""
import hmac
import secrets
from datetime import date
from decimal import Decimal
from typing import Annotated
from urllib.parse import parse_qs
from xml.etree import ElementTree as ET

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import Field
from sqlalchemy import select

from app import payments, shipping
from app.config import settings
from app.deps import SessionDep
from app.models import Customer, CustomerType, Order, OrderItem, OrderStatus, Payment, Product, Shipment
from app.ratelimit import limiter
from app.schemas import Email, In
from app.services import Conflict, DomainError, NotFound, audit, expire_unpaid_orders

router = APIRouter(prefix="/public", tags=["public"])
webhooks = APIRouter(prefix="/webhooks", tags=["webhooks"])

SITE_LINE = "Aurora%"  # the site sells only the new line
Token = Annotated[str, Query(alias="t", min_length=16, max_length=64)]
read_limit = Depends(limiter("public-read", 120, 60))


class PublicItem(In):
    sku: str = Field(min_length=1, max_length=30, pattern=r"^[A-Z0-9][A-Z0-9-]*$")
    qty: int = Field(ge=1, le=50)


class PublicOrderCreate(In):
    name: str = Field(min_length=2, max_length=120)
    email: Email
    phone: str = Field(pattern=r"^\+?[0-9 ()-]{10,20}$")
    city: str = Field(min_length=2, max_length=120)
    warehouse: str = Field(min_length=2, max_length=200)
    note: str | None = Field(default=None, max_length=500)
    items: list[PublicItem] = Field(min_length=1, max_length=20)


def _site_products(session) -> list[Product]:
    return list(session.scalars(select(Product).where(Product.line.ilike(SITE_LINE)).order_by(Product.id)))


def _load_order(session, order_id: int, token: str) -> Order:
    order = session.get(Order, order_id)
    # same answer for "no such order" and "wrong token": do not reveal which order ids exist
    if order is None or not order.public_token or not hmac.compare_digest(order.public_token.encode(), token.encode()):
        raise NotFound("Order not found")
    return order


# ---------------- catalog ----------------
@router.get("/products", dependencies=[read_limit])
def products(session: SessionDep):
    expire_unpaid_orders(session, settings.unpaid_order_ttl_minutes)  # frees stock held by abandoned carts
    return [
        {"sku": p.sku, "name": p.name, "line": p.line, "price": p.price, "unit": p.unit, "in_stock": p.stock_qty - p.reserved_qty > 0}
        for p in _site_products(session)
    ]


# ---------------- delivery (Nova Poshta) ----------------
@router.get("/shipping/cities", dependencies=[read_limit])
def cities(q: Annotated[str, Query(min_length=2, max_length=60)]):
    try:
        return shipping.search_cities(q)
    except shipping.ShippingError as exc:
        raise _bad_gateway(exc) from exc


@router.get("/shipping/warehouses", dependencies=[read_limit])
def warehouses(city: Annotated[str, Query(min_length=2, max_length=120)], q: Annotated[str, Query(max_length=60)] = ""):
    try:
        return shipping.list_warehouses(city, q)
    except shipping.ShippingError as exc:
        raise _bad_gateway(exc) from exc


class BadGateway(DomainError):
    status_code = 502


def _bad_gateway(exc: Exception) -> BadGateway:
    return BadGateway("Delivery service is temporarily unavailable")


# ---------------- orders ----------------
@router.post(
    "/orders",
    status_code=201,
    dependencies=[Depends(limiter("public-orders", settings.public_orders_per_window, settings.public_orders_window_seconds))],
)
def create_order(body: PublicOrderCreate, session: SessionDep):
    expire_unpaid_orders(session, settings.unpaid_order_ttl_minutes)
    skus = [i.sku for i in body.items]
    if len(skus) != len(set(skus)):
        raise Conflict("each product may appear only once in an order")
    by_sku = {p.sku: p for p in _site_products(session)}
    unknown = [s for s in skus if s not in by_sku]
    if unknown:
        raise NotFound(f"Unknown product: {unknown[0]}")

    customer = session.scalar(
        select(Customer).where(Customer.email == body.email, Customer.type == CustomerType.website).limit(1)
    )
    if customer is None:  # an existing record is reused as is: a stranger cannot edit it by submitting the same e-mail
        customer = Customer(name=body.name, type=CustomerType.website, email=body.email, phone=body.phone, city=body.city)
        session.add(customer)

    order = Order(customer=customer, source="website", status=OrderStatus.new, note=body.note,
                  public_token=secrets.token_urlsafe(24))
    for item in body.items:
        product = by_sku[item.sku]
        order.items.append(OrderItem(product_id=product.id, qty=Decimal(item.qty), unit_price=product.price))
    order.shipment = Shipment(city=body.city, warehouse=body.warehouse, recipient_name=body.name, recipient_phone=body.phone)
    session.add(order)
    session.flush()
    total = sum((i.qty * i.unit_price for i in order.items), Decimal(0))
    payment = payments.create_payment(session, order, total)
    audit(session, "order.create", {"id": order.id, "source": "website", "items": len(body.items)}, actor="site")
    session.commit()
    return {
        "order_id": order.id,
        "token": order.public_token,
        "total": total,
        "checkout": payments.checkout_info(payment, order.public_token),
    }


@router.get("/orders/{order_id}", dependencies=[read_limit])
def order_view(order_id: int, t: Token, session: SessionDep):
    order = _load_order(session, order_id, t)
    last = max(order.payments, key=lambda p: p.id, default=None)
    paid = any(p.status == "paid" for p in order.payments)
    ship = order.shipment
    return {
        "id": order.id,
        "status": order.status,
        "created_at": order.created_at,
        "items": [{"sku": i.product.sku, "name": i.product.name, "qty": i.qty, "unit_price": i.unit_price} for i in order.items],
        "total": sum((i.qty * i.unit_price for i in order.items), Decimal(0)),
        "payment": "paid" if paid else (last.status if last else None),
        "shipment": {"city": ship.city, "warehouse": ship.warehouse, "ttn": ship.ttn} if ship else None,
    }


@router.get("/orders/{order_id}/tracking", dependencies=[read_limit])
def order_tracking(order_id: int, t: Token, session: SessionDep):
    order = _load_order(session, order_id, t)
    if order.shipment is None:
        raise NotFound("Order not found")
    try:
        return shipping.track(order.shipment, order.status)
    except shipping.ShippingError as exc:
        raise _bad_gateway(exc) from exc


@router.post("/orders/{order_id}/payment", dependencies=[Depends(limiter("public-pay", 10, 600))])
def retry_payment(order_id: int, t: Token, session: SessionDep):
    """New payment attempt for an unpaid order (e.g. after a failed one)."""
    order = _load_order(session, order_id, t)
    if order.status != OrderStatus.new or any(p.status == "paid" for p in order.payments):
        raise Conflict("This order does not need a payment")
    total = sum((i.qty * i.unit_price for i in order.items), Decimal(0))
    payment = payments.create_payment(session, order, total)
    session.commit()
    return {"checkout": payments.checkout_info(payment, order.public_token)}


# ---------------- payments ----------------
@router.post("/payments/{payment_id}/simulate", dependencies=[Depends(limiter("public-pay", 10, 600))])
def simulate_payment(
    payment_id: int, t: Token, session: SessionDep, outcome: Annotated[str, Query(pattern="^(success|failure)$")]
):
    """Mock checkout button. Exists only in PAYMENTS_MODE=mock; builds a signed callback and verifies it like a real one."""
    if settings.payments_mode != "mock":
        raise NotFound("Not found")
    payment = session.get(Payment, payment_id)
    if payment is None:
        raise NotFound("Not found")
    _load_order(session, payment.order_id, t)  # proves the caller owns this order
    data, signature = payments.mock_callback(payment, outcome)
    payments.process_callback(session, data, signature)
    return {"payment": payment.status, "order_id": payment.order_id}


@webhooks.post("/liqpay")
async def liqpay_callback(request: Request, session: SessionDep):
    """LiqPay server-to-server callback: form body `data=...&signature=...`. The signature is mandatory."""
    form = parse_qs((await request.body()).decode(errors="replace"), max_num_fields=10)
    data = (form.get("data") or [""])[0]
    signature = (form.get("signature") or [""])[0]
    if not data or not signature or len(data) > 8192:
        raise payments.Invalid("Missing data or signature")
    payments.process_callback(session, data, signature)
    return PlainTextResponse("ok")


# ---------------- product feed for Prom.ua (YML) ----------------
@router.get("/feeds/prom.yml", dependencies=[read_limit])
def prom_feed(session: SessionDep):
    """YML catalog (the format Prom.ua imports). Built with ElementTree, so all text is XML-escaped."""
    root = ET.Element("yml_catalog", date=date.today().strftime("%Y-%m-%d 00:00"))
    shop = ET.SubElement(root, "shop")
    ET.SubElement(shop, "name").text = "Aurora concept demo"
    ET.SubElement(shop, "company").text = "Concept demo (not an official shop)"
    ET.SubElement(shop, "url").text = settings.site_url
    currencies = ET.SubElement(shop, "currencies")
    ET.SubElement(currencies, "currency", id="UAH", rate="1")
    categories = ET.SubElement(shop, "categories")
    ET.SubElement(categories, "category", id="1").text = "Aurora"
    offers = ET.SubElement(shop, "offers")
    for p in _site_products(session):
        available = max(p.stock_qty - p.reserved_qty, 0)  # what is not already promised to open orders
        offer = ET.SubElement(offers, "offer", id=p.sku, available="true" if available > 0 else "false")
        ET.SubElement(offer, "url").text = f"{settings.site_url}/product/{p.sku}"
        ET.SubElement(offer, "price").text = f"{p.price:.2f}"
        ET.SubElement(offer, "currencyId").text = "UAH"
        ET.SubElement(offer, "categoryId").text = "1"
        ET.SubElement(offer, "name").text = p.name
        ET.SubElement(offer, "vendor").text = "Aurora concept"
        ET.SubElement(offer, "stock_quantity").text = str(int(available))
    xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return Response(content=xml, media_type="application/xml")
