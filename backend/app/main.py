from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_session

app = FastAPI(title="Confectionery Inventory API", version="0.1.0")


@app.get("/health")
def health(session: Session = Depends(get_session)) -> dict[str, str]:
    """Liveness + DB check (used later by Uptime Kuma)."""
    session.execute(text("SELECT 1"))
    return {"status": "ok"}
