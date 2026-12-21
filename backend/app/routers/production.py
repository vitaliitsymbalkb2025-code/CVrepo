"""Production batches, purchase requests and read-only journals."""
from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.deps import Limit, Offset, SessionDep
from app.models import (
    AuditLog,
    BatchStatus,
    Product,
    ProductionBatch,
    PurchaseRequest,
    PurchaseStatus,
    RawMaterial,
    StockMovement,
    Supplier,
)
from app.schemas import (
    AuditCreate,
    AuditOut,
    BatchCreate,
    BatchOut,
    BatchStatusChange,
    MovementOut,
    PurchaseCreate,
    PurchaseOut,
    PurchaseStatusChange,
)
from app.security import require_api_key
from app.services import audit, change_batch_status, change_purchase_status, get_or_404

router = APIRouter(dependencies=[Depends(require_api_key)])


# ---------------- production batches ----------------
@router.get("/batches", response_model=list[BatchOut], tags=["production"])
def list_batches(session: SessionDep, status: BatchStatus | None = None, limit: Limit = 50, offset: Offset = 0):
    stmt = select(ProductionBatch).order_by(ProductionBatch.id.desc())
    if status:
        stmt = stmt.where(ProductionBatch.status == status)
    return session.scalars(stmt.limit(limit).offset(offset)).all()


@router.post("/batches", response_model=BatchOut, status_code=201, tags=["production"])
def create_batch(body: BatchCreate, session: SessionDep):
    get_or_404(session, Product, body.product_id)
    obj = ProductionBatch(**body.model_dump(), status=BatchStatus.planned)
    session.add(obj)
    session.flush()
    audit(session, "batch.create", {"id": obj.id, "product_id": obj.product_id, "qty": obj.qty})
    session.commit()
    return obj


@router.get("/batches/{batch_id}", response_model=BatchOut, tags=["production"])
def get_batch(batch_id: int, session: SessionDep):
    return get_or_404(session, ProductionBatch, batch_id)


@router.post("/batches/{batch_id}/status", response_model=BatchOut, tags=["production"])
def set_batch_status(batch_id: int, body: BatchStatusChange, session: SessionDep):
    """Moving to 'done' consumes raw materials by recipe and adds finished product (one transaction)."""
    batch = change_batch_status(session, batch_id, body.status)
    session.commit()
    return batch


# ---------------- purchase requests ----------------
@router.get("/purchase-requests", response_model=list[PurchaseOut], tags=["purchasing"])
def list_purchases(session: SessionDep, status: PurchaseStatus | None = None, limit: Limit = 50, offset: Offset = 0):
    stmt = select(PurchaseRequest).order_by(PurchaseRequest.id.desc())
    if status:
        stmt = stmt.where(PurchaseRequest.status == status)
    return session.scalars(stmt.limit(limit).offset(offset)).all()


@router.post("/purchase-requests", response_model=PurchaseOut, status_code=201, tags=["purchasing"])
def create_purchase(body: PurchaseCreate, session: SessionDep):
    material = get_or_404(session, RawMaterial, body.raw_material_id)
    supplier_id = body.supplier_id if body.supplier_id is not None else material.supplier_id
    if supplier_id is not None:
        get_or_404(session, Supplier, supplier_id)
    obj = PurchaseRequest(
        raw_material_id=material.id, supplier_id=supplier_id, qty=body.qty, status=PurchaseStatus.draft
    )
    session.add(obj)
    session.flush()
    audit(session, "purchase.create", {"id": obj.id, "raw_material_id": material.id, "qty": body.qty})
    session.commit()
    return obj


@router.get("/purchase-requests/{purchase_id}", response_model=PurchaseOut, tags=["purchasing"])
def get_purchase(purchase_id: int, session: SessionDep):
    return get_or_404(session, PurchaseRequest, purchase_id)


@router.post("/purchase-requests/{purchase_id}/status", response_model=PurchaseOut, tags=["purchasing"])
def set_purchase_status(purchase_id: int, body: PurchaseStatusChange, session: SessionDep):
    """Moving to 'received' adds the quantity to raw material stock."""
    obj = change_purchase_status(session, purchase_id, body.status)
    session.commit()
    return obj


# ---------------- journals (read-only) ----------------
@router.get("/stock-movements", response_model=list[MovementOut], tags=["journals"])
def list_movements(
    session: SessionDep,
    raw_material_id: int | None = None,
    product_id: int | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    stmt = select(StockMovement).order_by(StockMovement.id.desc())
    if raw_material_id:
        stmt = stmt.where(StockMovement.raw_material_id == raw_material_id)
    if product_id:
        stmt = stmt.where(StockMovement.product_id == product_id)
    return session.scalars(stmt.limit(limit).offset(offset)).all()


@router.get("/audit-log", response_model=list[AuditOut], tags=["journals"])
def list_audit(session: SessionDep, action: str | None = None, limit: Limit = 50, offset: Offset = 0):
    stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if action:
        stmt = stmt.where(AuditLog.action == action)
    return session.scalars(stmt.limit(limit).offset(offset)).all()


@router.post("/audit-log", response_model=AuditOut, status_code=201, tags=["journals"])
def write_audit(body: AuditCreate, session: SessionDep):
    """Lets the agent / bot journal their own actions (the log is append-only: no update or delete)."""
    row = AuditLog(**body.model_dump())
    session.add(row)
    session.commit()
    return row
