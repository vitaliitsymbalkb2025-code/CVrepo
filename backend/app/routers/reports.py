"""Read-only planning reports (used by the agent tools)."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app import reports
from app.deps import SessionDep
from app.schemas import FeasibilityIn
from app.security import require_api_key
from app.services import get_or_404
from app.models import Order

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[Depends(require_api_key)])


@router.get("/stock")
def stock(session: SessionDep, query: Annotated[str | None, Query(max_length=60)] = None, low_only: bool = False):
    return reports.stock_report(session, query, low_only)


@router.post("/feasibility")
def feasibility(body: FeasibilityIn, session: SessionDep):
    return reports.feasibility(session, [(i.product, i.qty) for i in body.items])


@router.get("/feasibility/order/{order_id}")
def order_feasibility(order_id: int, session: SessionDep):
    order = get_or_404(session, Order, order_id)
    result = reports.feasibility(session, [(i.product_id, i.qty) for i in order.items], ahead_of_order=order.id)
    return {"order_id": order.id, "status": order.status, **result}


@router.get("/purchase-suggestions")
def purchase_suggestions(session: SessionDep):
    return reports.purchase_suggestions(session)


@router.get("/production-plan")
def production_plan(session: SessionDep, days: Annotated[int, Query(ge=1, le=31)] = 7):
    return reports.production_plan(session, days)


@router.get("/sales")
def sales(session: SessionDep, days: Annotated[int, Query(ge=1, le=366)] = 30):
    return reports.sales_report(session, days)
