"""Pydantic schemas. Input models forbid unknown fields and bound every number/string."""
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app.models import BatchStatus, CustomerType, OrderStatus, PurchaseStatus

Qty = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3)]
QtyNonNeg = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=3)]
RecipeQty = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=4)]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Name = Annotated[str, Field(min_length=1, max_length=120)]
Email = Annotated[str, Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- suppliers ----
class SupplierCreate(In):
    name: Name
    contact: str | None = Field(default=None, max_length=200)


class SupplierUpdate(In):
    name: Name | None = None
    contact: str | None = Field(default=None, max_length=200)


class SupplierOut(Out):
    id: int
    name: str
    contact: str | None


# ---- raw materials ----
class RawMaterialCreate(In):
    name: Name
    unit: str = Field(min_length=1, max_length=10)
    stock_qty: QtyNonNeg = Decimal(0)
    min_stock: QtyNonNeg = Decimal(0)
    unit_price: Money
    supplier_id: int | None = None


class RawMaterialUpdate(In):
    """stock_qty is intentionally absent: stock changes only via /adjust (journaled)."""

    name: Name | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=10)
    min_stock: QtyNonNeg | None = None
    unit_price: Money | None = None
    supplier_id: int | None = None


class RawMaterialOut(Out):
    id: int
    name: str
    unit: str
    stock_qty: Decimal
    min_stock: Decimal
    unit_price: Decimal
    supplier_id: int | None


class StockAdjust(In):
    """Either a change (`delta`) or a new absolute level (`set_qty` + `expected_qty`).

    `expected_qty` is the stock the user saw when typing the new value. If the real stock changed meanwhile
    (an order shipped, a batch finished), the request is rejected instead of silently overwriting that change.
    """

    delta: Annotated[Decimal, Field(max_digits=12, decimal_places=3)] | None = None
    set_qty: QtyNonNeg | None = None
    expected_qty: QtyNonNeg | None = None
    reason: Literal["adjustment", "write_off", "purchase"] = "adjustment"

    @model_validator(mode="after")
    def one_mode(self) -> "StockAdjust":
        if (self.delta is None) == (self.set_qty is None):
            raise ValueError("give either delta or set_qty")
        if self.delta is not None and self.delta == 0:
            raise ValueError("delta must not be zero")
        if self.set_qty is not None and self.expected_qty is None:
            raise ValueError("set_qty needs expected_qty (the stock you saw)")
        return self


# ---- products and recipes ----
class ProductCreate(In):
    sku: str = Field(min_length=1, max_length=30, pattern=r"^[A-Z0-9][A-Z0-9-]*$")
    line: str = Field(min_length=1, max_length=60)
    name: Annotated[str, Field(min_length=1, max_length=160)]
    unit: str = Field(default="pcs", min_length=1, max_length=10)
    price: Money
    stock_qty: QtyNonNeg = Decimal(0)


class ProductUpdate(In):
    line: str | None = Field(default=None, min_length=1, max_length=60)
    name: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=10)
    price: Money | None = None


class RecipeItemIn(In):
    raw_material_id: int
    qty_per_unit: RecipeQty


class RecipeItemOut(Out):
    raw_material_id: int
    qty_per_unit: Decimal


class ProductOut(Out):
    id: int
    sku: str
    line: str
    name: str
    unit: str
    price: Decimal
    stock_qty: Decimal
    reserved_qty: Decimal  # qty in open orders (not shipped yet)
    recipe: list[RecipeItemOut]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def available_qty(self) -> Decimal:
        """What can still be promised to a new customer. Never negative: the shortfall is `to_produce_qty`."""
        return max(self.stock_qty - self.reserved_qty, Decimal(0))

    @computed_field  # type: ignore[prop-decorator]
    @property
    def to_produce_qty(self) -> Decimal:
        """Open orders exceed stock by this much: a production batch is needed."""
        return max(self.reserved_qty - self.stock_qty, Decimal(0))


# ---- customers ----
class CustomerCreate(In):
    name: Annotated[str, Field(min_length=1, max_length=160)]
    type: CustomerType
    email: Email | None = None
    phone: str | None = Field(default=None, max_length=40)
    city: str | None = Field(default=None, max_length=80)


class CustomerUpdate(In):
    name: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    type: CustomerType | None = None
    email: Email | None = None
    phone: str | None = Field(default=None, max_length=40)
    city: str | None = Field(default=None, max_length=80)


class CustomerOut(Out):
    id: int
    name: str
    type: CustomerType
    email: str | None
    phone: str | None
    city: str | None


# ---- orders ----
class OrderItemIn(In):
    product_id: int
    qty: Qty


class OrderCreate(In):
    customer_id: int
    source: Literal["manual", "website", "marketplace", "agent"] = "manual"
    note: str | None = Field(default=None, max_length=1000)
    items: list[OrderItemIn] = Field(min_length=1, max_length=100)

    @field_validator("items")
    @classmethod
    def unique_products(cls, items: list[OrderItemIn]) -> list[OrderItemIn]:
        ids = [i.product_id for i in items]
        if len(ids) != len(set(ids)):
            raise ValueError("each product may appear only once in an order")
        return items


class OrderItemOut(Out):
    id: int
    product_id: int
    qty: Decimal
    unit_price: Decimal


class ShipmentOut(Out):
    carrier: str
    city: str
    warehouse: str
    recipient_name: str
    recipient_phone: str
    ttn: str | None


class PaymentOut(Out):
    provider: str
    amount: Decimal
    status: str
    paid_at: datetime | None


class OrderOut(Out):
    id: int
    customer_id: int
    status: OrderStatus
    source: str
    note: str | None
    created_at: datetime
    items: list[OrderItemOut]
    shipment: ShipmentOut | None = None  # website orders only: lets the admin card show delivery and waybill
    payments: list[PaymentOut] = []

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total(self) -> Decimal:
        return sum((i.qty * i.unit_price for i in self.items), Decimal(0)).quantize(Decimal("0.01"))


class OrderStatusChange(In):
    status: OrderStatus


# ---- production batches ----
class BatchCreate(In):
    product_id: int
    qty: Qty
    planned_date: date | None = None


class BatchOut(Out):
    id: int
    product_id: int
    qty: Decimal
    status: BatchStatus
    planned_date: date | None
    finished_at: datetime | None


class BatchStatusChange(In):
    status: BatchStatus


# ---- purchase requests ----
class PurchaseCreate(In):
    raw_material_id: int
    qty: Qty
    supplier_id: int | None = None  # defaults to the material's supplier


class PurchaseOut(Out):
    id: int
    supplier_id: int | None
    raw_material_id: int
    qty: Decimal
    status: PurchaseStatus
    created_at: datetime


class PurchaseStatusChange(In):
    status: PurchaseStatus


# ---- journals (read-only) ----
class MovementOut(Out):
    id: int
    raw_material_id: int | None
    product_id: int | None
    delta: Decimal
    reason: str
    ref: str | None
    created_at: datetime


class AuditOut(Out):
    id: int
    actor: str
    action: str
    payload: dict | None
    confirmed: bool | None
    created_at: datetime


class AuditCreate(In):
    """Written by the agent / bot: who did what, with which arguments, and whether the user confirmed."""

    actor: str = Field(min_length=1, max_length=60)
    action: str = Field(min_length=1, max_length=60, pattern=r"^[a-z0-9_.:-]+$")
    payload: dict | None = None
    confirmed: bool | None = None


class FeasibilityItem(In):
    product: str = Field(min_length=1, max_length=30, description="SKU or numeric id")
    qty: Qty


class FeasibilityIn(In):
    items: list[FeasibilityItem] = Field(min_length=1, max_length=50)
