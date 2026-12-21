from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.routers import auth, catalog, production, public, reports, sales
from app.services import DomainError

app = FastAPI(title="Confectionery Inventory API", version="0.7.0")

app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(sales.router)
app.include_router(production.router)
app.include_router(reports.router)
app.include_router(public.router)
app.include_router(public.webhooks)


@app.exception_handler(DomainError)
def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(IntegrityError)
def integrity_error_handler(_: Request, exc: IntegrityError) -> JSONResponse:
    # unique / foreign key / check violations: the session is rolled back when it closes.
    # Details are NOT returned to the client (could leak schema); they stay in server logs.
    return JSONResponse(status_code=409, content={"detail": "Conflicts with existing data or constraints"})


@app.get("/health")
def health(session: Session = Depends(get_session)) -> dict[str, str]:
    """Liveness + DB check (public, used later by Uptime Kuma)."""
    session.execute(text("SELECT 1"))
    return {"status": "ok"}
