"""Thin REST client for the backend. The agent has NO database access: only what the API allows."""
from typing import Any

import httpx


class BackendError(Exception):
    """Backend refused or failed. The message is safe to show to the user / the model."""


class Backend:
    def __init__(self, base_url: str, token: str, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            base_url=base_url, headers={"X-API-Key": token}, timeout=15.0, transport=transport
        )

    def request(self, method: str, path: str, *, params: dict | None = None, json: Any = None) -> Any:
        try:
            r = self._http.request(method, path, params=params, json=json)
        except httpx.HTTPError as e:
            raise BackendError(f"Backend is unreachable: {type(e).__name__}") from e
        if r.status_code >= 400:
            detail: Any
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text[:200]
            if r.status_code == 401:
                raise BackendError("Backend rejected the API key (check API_ADMIN_TOKEN)")
            raise BackendError(f"{r.status_code}: {detail}")
        return r.json() if r.content else None

    def get(self, path: str, **params: Any) -> Any:
        return self.request("GET", path, params={k: v for k, v in params.items() if v is not None})

    def post(self, path: str, json: Any) -> Any:
        return self.request("POST", path, json=json)

    def audit(self, actor: str, action: str, payload: dict | None = None, confirmed: bool | None = None) -> None:
        self.post("/audit-log", {"actor": actor, "action": action, "payload": payload, "confirmed": confirmed})
