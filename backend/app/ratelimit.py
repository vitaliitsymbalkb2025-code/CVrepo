"""Tiny in-memory sliding-window rate limiter for public endpoints.

Simple on purpose: one API process, state is lost on restart. For several instances use Redis (or the
reverse proxy). The site's nginx also has its own limit_req as a first line of defence.
"""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def client_ip(request: Request) -> str:
    # The API port is localhost-only; the site's nginx overwrites X-Real-IP with the real peer address.
    return request.headers.get("x-real-ip") or (request.client.host if request.client else "unknown")


def check(bucket: str, ip: str, limit: int, window: int) -> None:
    now = time.monotonic()
    q = _hits[(bucket, ip)]
    while q and q[0] <= now - window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(status_code=429, detail="Too many requests, try again later",
                            headers={"Retry-After": str(window)})
    q.append(now)


def limiter(bucket: str, limit: int, window: int):
    """FastAPI dependency factory: Depends(limiter("orders", 5, 600))."""

    def dep(request: Request) -> None:
        check(bucket, client_ip(request), limit, window)

    return dep


def reset() -> None:
    _hits.clear()
