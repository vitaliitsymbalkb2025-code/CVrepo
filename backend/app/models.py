"""SQLAlchemy 2 models for the small confectionery-ingredients factory.

Quantities use Numeric (never float) so stock arithmetic is exact.
Enums are stored as plain strings (native_enum=False) to keep migrations simple.
"""
import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    select,
)
from sqlalchemy.orm import Mapped, column_property, mapped_column, relationship

from app.db import Base

QTY = Numeric(12, 3)
MONEY = Numeric(12, 2)


def _enum(cls: type[enum.Enum]) -> Enum:
    return Enum(cls, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])


class CustomerType(str, enum.Enum):
    confectioner = "confectioner"
    bakery = "bakery"
    shop = "shop"
    website = "website"
    marketplace = "marketplace"


class OrderStatus(str, enum.Enum):
    new = "new"
    confirmed = "confirmed"
    in_production = "in_production"
    shipped = "shipped"
    delivered = "delivered"
    cancelled = "cancelled"


class BatchStatus(str, enum.Enum):
    planned = "planned"
    in_progress = "in_progress"
    done = "done"
    cancelled = "cancelled"


class PurchaseStatus(str, enum.Enum):
    draft = "draft"
    sent = "sent"
    received = "received"
    cancelled = "cancelled"


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    contact: Mapped[str | None] = mapped_column(String(200))


class RawMaterial(Base):
    __tablename__ = "raw_materials"
    __table_args__ = (CheckConstraint("stock_qty >= 0", name="ck_raw_materials_stock_nonneg"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    unit: Mapped[str] = mapped_column(String(10))  # kg, l, pcs
    stock_qty: Mapped[Decimal] = mapped_column(QTY, default=0)
    min_stock: Mapped[Decimal] = mapped_column(QTY, default=0)
    unit_price: Mapped[Decimal] = mapped_column(MONEY)
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"))

    supplier: Mapped[Supplier | None] = relationship()


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (CheckConstraint("stock_qty >= 0", name="ck_products_stock_nonneg"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(30), unique=True)
    line: Mapped[str] = mapped_column(String(60))  # product line, e.g. "Mastic"
    name: Mapped[str] = mapped_column(String(160))
    unit: Mapped[str] = mapped_column(String(10), default="pcs")
    price: Mapped[Decimal] = mapped_column(MONEY)
    stock_qty: Mapped[Decimal] = mapped_column(QTY, default=0)

    recipe: Mapped[list["RecipeItem"]] = relationship(back_populates="product", cascade="all, delete-orphan")


class RecipeItem(Base):
    """How much raw material is needed for ONE unit of a product."""

    __tablename__ = "recipes"
    __table_args__ = (
        UniqueConstraint("product_id", "raw_material_id", name="uq_recipes_product_material"),
        CheckConstraint("qty_per_unit > 0", name="ck_recipes_qty_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    raw_material_id: Mapped[int] = mapped_column(ForeignKey("raw_materials.id"))
    qty_per_unit: Mapped[Decimal] = mapped_column(Numeric(12, 4))

    product: Mapped[Product] = relationship(back_populates="recipe")
    raw_material: Mapped[RawMaterial] = relationship()


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    type: Mapped[CustomerType] = mapped_column(_enum(CustomerType))
    email: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(40))
    city: Mapped[str | None] = mapped_column(String(80))


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    status: Mapped[OrderStatus] = mapped_column(_enum(OrderStatus), default=OrderStatus.new)
    source: Mapped[str] = mapped_column(String(30), default="manual")  # manual, website, marketplace, agent
    note: Mapped[str | None] = mapped_column(Text)
    # Capability token for the public site: whoever has it may view this order (set only for website orders)
    public_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    customer: Mapped[Customer] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    shipment: Mapped["Shipment | None"] = relationship(back_populates="order", cascade="all, delete-orphan")
    payments: Mapped[list["Payment"]] = relationship(back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("qty > 0", name="ck_order_items_qty_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    qty: Mapped[Decimal] = mapped_column(QTY)
    unit_price: Mapped[Decimal] = mapped_column(MONEY)  # price at the moment of the order

    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()


class Shipment(Base):
    """Delivery of an order by Nova Poshta. The TTN (waybill number) appears when the order is shipped."""

    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), unique=True)
    carrier: Mapped[str] = mapped_column(String(20), default="nova_poshta")
    city: Mapped[str] = mapped_column(String(120))
    warehouse: Mapped[str] = mapped_column(String(200))
    recipient_name: Mapped[str] = mapped_column(String(120))
    recipient_phone: Mapped[str] = mapped_column(String(40))
    ttn: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    order: Mapped[Order] = relationship(back_populates="shipment")


class Payment(Base):
    """One payment attempt. Status changes ONLY through a signed provider callback."""

    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount > 0", name="ck_payments_amount_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(String(20))  # mock | liqpay
    amount: Mapped[Decimal] = mapped_column(MONEY)
    currency: Mapped[str] = mapped_column(String(3), default="UAH")
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | paid | failed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    order: Mapped[Order] = relationship(back_populates="payments")


class ProductionBatch(Base):
    __tablename__ = "production_batches"
    __table_args__ = (CheckConstraint("qty > 0", name="ck_batches_qty_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    qty: Mapped[Decimal] = mapped_column(QTY)
    status: Mapped[BatchStatus] = mapped_column(_enum(BatchStatus), default=BatchStatus.planned)
    planned_date: Mapped[date | None]
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    product: Mapped[Product] = relationship()


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"
    __table_args__ = (CheckConstraint("qty > 0", name="ck_purchase_qty_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"))
    raw_material_id: Mapped[int] = mapped_column(ForeignKey("raw_materials.id"))
    qty: Mapped[Decimal] = mapped_column(QTY)
    status: Mapped[PurchaseStatus] = mapped_column(_enum(PurchaseStatus), default=PurchaseStatus.draft)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    supplier: Mapped[Supplier | None] = relationship()
    raw_material: Mapped[RawMaterial] = relationship()


class StockMovement(Base):
    """Journal of every stock change. Exactly one of raw_material_id / product_id is set."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint(
            "(raw_material_id IS NOT NULL) <> (product_id IS NOT NULL)",
            name="ck_stock_movements_one_target",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    raw_material_id: Mapped[int | None] = mapped_column(ForeignKey("raw_materials.id"))
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    delta: Mapped[Decimal] = mapped_column(QTY)  # + incoming, - outgoing
    reason: Mapped[str] = mapped_column(String(40))  # purchase, production_use, production_output, sale, adjustment
    ref: Mapped[str | None] = mapped_column(String(60))  # e.g. "batch:12", "order:5"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    """Every action made by the agent, bot or admin (who, what, with which arguments)."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(60))  # e.g. "agent:cli", "telegram:123", "admin"
    action: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict | None] = mapped_column(JSON)
    confirmed: Mapped[bool | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---- stock reservation ----
# An open order (new / confirmed / in_production) reserves its items. Stock itself is still deducted only at
# "shipped". Reserved quantity is DERIVED from the open orders, never stored: it cannot drift out of sync, and
# cancelling or shipping an order releases it automatically.
OPEN_ORDER_STATUSES = (OrderStatus.new, OrderStatus.confirmed, OrderStatus.in_production)

Product.reserved_qty = column_property(  # type: ignore[attr-defined]
    select(func.coalesce(func.sum(OrderItem.qty), 0))
    .join(Order, Order.id == OrderItem.order_id)
    .where(OrderItem.product_id == Product.id, Order.status.in_(OPEN_ORDER_STATUSES))
    .correlate_except(OrderItem, Order)
    .scalar_subquery(),
    deferred=False,
)
