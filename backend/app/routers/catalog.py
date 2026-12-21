"""Suppliers, raw materials, products and recipes."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy import select

from app.deps import Limit, Offset, SessionDep
from app.models import Product, RawMaterial, RecipeItem, StockMovement, Supplier
from app.schemas import (
    ProductCreate,
    ProductOut,
    ProductUpdate,
    RawMaterialCreate,
    RawMaterialOut,
    RawMaterialUpdate,
    RecipeItemIn,
    StockAdjust,
    SupplierCreate,
    SupplierOut,
    SupplierUpdate,
)
from app.security import require_api_key
from app.services import Invalid, apply_patch, audit, change_stock, get_or_404

router = APIRouter(dependencies=[Depends(require_api_key)])


# ---------------- suppliers ----------------
@router.get("/suppliers", response_model=list[SupplierOut], tags=["suppliers"])
def list_suppliers(session: SessionDep, limit: Limit = 50, offset: Offset = 0):
    return session.scalars(select(Supplier).order_by(Supplier.id).limit(limit).offset(offset)).all()


@router.post("/suppliers", response_model=SupplierOut, status_code=201, tags=["suppliers"])
def create_supplier(body: SupplierCreate, session: SessionDep):
    obj = Supplier(**body.model_dump())
    session.add(obj)
    session.flush()
    audit(session, "supplier.create", {"id": obj.id, "name": obj.name})
    session.commit()
    return obj


@router.get("/suppliers/{supplier_id}", response_model=SupplierOut, tags=["suppliers"])
def get_supplier(supplier_id: int, session: SessionDep):
    return get_or_404(session, Supplier, supplier_id)


@router.patch("/suppliers/{supplier_id}", response_model=SupplierOut, tags=["suppliers"])
def update_supplier(supplier_id: int, body: SupplierUpdate, session: SessionDep):
    obj = get_or_404(session, Supplier, supplier_id)
    apply_patch(obj, body.model_dump(exclude_unset=True), nullable={"contact"})
    audit(session, "supplier.update", {"id": obj.id})
    session.commit()
    return obj


@router.delete("/suppliers/{supplier_id}", status_code=204, tags=["suppliers"])
def delete_supplier(supplier_id: int, session: SessionDep):
    obj = get_or_404(session, Supplier, supplier_id)
    session.delete(obj)
    audit(session, "supplier.delete", {"id": supplier_id})
    session.commit()
    return Response(status_code=204)


# ---------------- raw materials ----------------
@router.get("/raw-materials", response_model=list[RawMaterialOut], tags=["raw materials"])
def list_raw_materials(session: SessionDep, low_stock: bool = False, limit: Limit = 50, offset: Offset = 0):
    stmt = select(RawMaterial).order_by(RawMaterial.id)
    if low_stock:
        stmt = stmt.where(RawMaterial.stock_qty < RawMaterial.min_stock)
    return session.scalars(stmt.limit(limit).offset(offset)).all()


@router.post("/raw-materials", response_model=RawMaterialOut, status_code=201, tags=["raw materials"])
def create_raw_material(body: RawMaterialCreate, session: SessionDep):
    if body.supplier_id is not None:
        get_or_404(session, Supplier, body.supplier_id)
    data = body.model_dump()
    initial = data.pop("stock_qty")
    obj = RawMaterial(**data, stock_qty=0)
    session.add(obj)
    session.flush()
    if initial > 0:
        change_stock(session, obj, initial, "opening_balance", "api")
    audit(session, "raw_material.create", {"id": obj.id, "name": obj.name})
    session.commit()
    return obj


@router.get("/raw-materials/{item_id}", response_model=RawMaterialOut, tags=["raw materials"])
def get_raw_material(item_id: int, session: SessionDep):
    return get_or_404(session, RawMaterial, item_id)


@router.patch("/raw-materials/{item_id}", response_model=RawMaterialOut, tags=["raw materials"])
def update_raw_material(item_id: int, body: RawMaterialUpdate, session: SessionDep):
    obj = get_or_404(session, RawMaterial, item_id)
    data = body.model_dump(exclude_unset=True)
    if data.get("supplier_id") is not None:
        get_or_404(session, Supplier, data["supplier_id"])
    apply_patch(obj, data, nullable={"supplier_id"})
    audit(session, "raw_material.update", {"id": obj.id, **data})
    session.commit()
    return obj


@router.post("/raw-materials/{item_id}/adjust", response_model=RawMaterialOut, tags=["raw materials"])
def adjust_raw_material(item_id: int, body: StockAdjust, session: SessionDep):
    obj = get_or_404(session, RawMaterial, item_id, lock=True)
    change_stock(session, obj, body.delta, body.reason, "api:adjust")
    audit(session, "raw_material.adjust", {"id": obj.id, "delta": body.delta, "reason": body.reason})
    session.commit()
    return obj


@router.delete("/raw-materials/{item_id}", status_code=204, tags=["raw materials"])
def delete_raw_material(item_id: int, session: SessionDep):
    obj = get_or_404(session, RawMaterial, item_id)
    session.delete(obj)
    audit(session, "raw_material.delete", {"id": item_id})
    session.commit()
    return Response(status_code=204)


# ---------------- products ----------------
@router.get("/products", response_model=list[ProductOut], tags=["products"])
def list_products(session: SessionDep, line: str | None = None, limit: Limit = 50, offset: Offset = 0):
    stmt = select(Product).order_by(Product.id)
    if line:
        stmt = stmt.where(Product.line == line)
    return session.scalars(stmt.limit(limit).offset(offset)).all()


@router.post("/products", response_model=ProductOut, status_code=201, tags=["products"])
def create_product(body: ProductCreate, session: SessionDep):
    data = body.model_dump()
    initial = data.pop("stock_qty")
    obj = Product(**data, stock_qty=0)
    session.add(obj)
    session.flush()
    if initial > 0:
        change_stock(session, obj, initial, "opening_balance", "api")
    audit(session, "product.create", {"id": obj.id, "sku": obj.sku})
    session.commit()
    return obj


@router.get("/products/{product_id}", response_model=ProductOut, tags=["products"])
def get_product(product_id: int, session: SessionDep):
    return get_or_404(session, Product, product_id)


@router.patch("/products/{product_id}", response_model=ProductOut, tags=["products"])
def update_product(product_id: int, body: ProductUpdate, session: SessionDep):
    obj = get_or_404(session, Product, product_id)
    data = body.model_dump(exclude_unset=True)
    apply_patch(obj, data)
    audit(session, "product.update", {"id": obj.id, **data})
    session.commit()
    return obj


@router.post("/products/{product_id}/adjust", response_model=ProductOut, tags=["products"])
def adjust_product(product_id: int, body: StockAdjust, session: SessionDep):
    obj = get_or_404(session, Product, product_id, lock=True)
    change_stock(session, obj, body.delta, body.reason, "api:adjust")
    audit(session, "product.adjust", {"id": obj.id, "delta": body.delta, "reason": body.reason})
    session.commit()
    return obj


@router.put("/products/{product_id}/recipe", response_model=ProductOut, tags=["products"])
def replace_recipe(product_id: int, body: list[RecipeItemIn], session: SessionDep):
    """Replace the whole recipe (qty of each raw material per ONE unit of product)."""
    obj = get_or_404(session, Product, product_id)
    ids = [i.raw_material_id for i in body]
    if len(ids) != len(set(ids)):
        raise Invalid("each raw material may appear only once in a recipe")
    for rm_id in ids:
        get_or_404(session, RawMaterial, rm_id)
    obj.recipe.clear()
    session.flush()  # delete old rows first, so the unique constraint is not hit
    for item in body:
        obj.recipe.append(RecipeItem(raw_material_id=item.raw_material_id, qty_per_unit=item.qty_per_unit))
    audit(session, "product.recipe", {"id": obj.id, "items": [i.model_dump() for i in body]})
    session.commit()
    return obj


@router.delete("/products/{product_id}", status_code=204, tags=["products"])
def delete_product(product_id: int, session: SessionDep):
    obj = get_or_404(session, Product, product_id)
    session.delete(obj)
    audit(session, "product.delete", {"id": product_id})
    session.commit()
    return Response(status_code=204)
