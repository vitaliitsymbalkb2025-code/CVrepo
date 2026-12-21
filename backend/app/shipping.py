"""Nova Poshta: city/warehouse lookup, waybill (TTN) creation and tracking.

SHIPPING_MODE=mock          no key needed: small built-in city list, fake TTN numbers, tracking derived from the order status.
SHIPPING_MODE=nova_poshta   real calls to https://api.novaposhta.ua/v2.0/json/ (needs NP_API_KEY; creating a TTN
                            also needs the sender refs from your Nova Poshta business cabinet, see .env.example).
The v2.0 API is one endpoint: POST JSON {apiKey, modelName, calledMethod, methodProperties}.
"""
import random
from datetime import datetime
from decimal import Decimal

import httpx

from app.config import settings
from app.models import Order, OrderStatus, Shipment

NP_URL = "https://api.novaposhta.ua/v2.0/json/"
UNIT_WEIGHT_KG = Decimal("0.6")  # rough weight of one pack incl. packaging, good enough for a demo


class ShippingError(Exception):
    """Carrier is unreachable or rejected the request. The public API turns it into HTTP 502."""


def _call(model: str, method: str, props: dict) -> list[dict]:
    body = {"apiKey": settings.np_api_key, "modelName": model, "calledMethod": method, "methodProperties": props}
    try:
        resp = httpx.post(NP_URL, json=body, timeout=10)
        resp.raise_for_status()
        payload = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ShippingError("Nova Poshta is not reachable") from exc
    if not payload.get("success"):
        errors = "; ".join(payload.get("errors") or ["unknown error"])
        raise ShippingError(f"Nova Poshta: {errors}")
    return payload.get("data") or []


# ---------------- mock data ----------------
_MOCK_CITIES = ["Київ", "Львів", "Одеса", "Харків", "Дніпро", "Івано-Франківськ", "Тернопіль"]
_MOCK_STREETS = ["вул. Центральна", "просп. Свободи", "вул. Лісова", "вул. Зелена", "вул. Базарна"]


def _mock_warehouses(city: str) -> list[str]:
    return [f"Відділення №{n}: {_MOCK_STREETS[(n + len(city)) % len(_MOCK_STREETS)]}, {n * 7}" for n in range(1, 9)]


def search_cities(query: str) -> list[str]:
    q = query.strip()
    if len(q) < 2:
        return []
    if settings.shipping_mode == "nova_poshta":
        return [c["Description"] for c in _call("Address", "getCities", {"FindByString": q, "Limit": "10"})]
    return [c for c in _MOCK_CITIES if c.lower().startswith(q.lower())][:10]


def list_warehouses(city: str, query: str = "") -> list[str]:
    if settings.shipping_mode == "nova_poshta":
        props = {"CityName": city, "Limit": "50", "FindByString": query}
        return [w["Description"] for w in _call("Address", "getWarehouses", props)]
    items = _mock_warehouses(city) if city in _MOCK_CITIES else []
    return [w for w in items if query.lower() in w.lower()]


# ---------------- waybill ----------------
def create_ttn(order: Order, shipment: Shipment, total: Decimal) -> str:
    if settings.shipping_mode != "nova_poshta":
        return "20450" + "".join(random.choices("0123456789", k=9))  # noqa: S311 (fake number for the demo)
    weight = max(Decimal("0.5"), sum((i.qty for i in order.items), Decimal(0)) * UNIT_WEIGHT_KG)
    props = {
        "NewAddress": "1",  # Nova Poshta creates the recipient from the fields below
        "PayerType": "Recipient",
        "PaymentMethod": "Cash",
        "CargoType": "Cargo",
        "ServiceType": "WarehouseWarehouse",
        "SeatsAmount": "1",
        "Weight": str(weight),
        "VolumeGeneral": "0.004",
        "Description": "Кондитерські інгредієнти",
        "Cost": str(int(total)),
        "DateTime": datetime.now().strftime("%d.%m.%Y"),
        "CitySender": settings.np_city_sender,
        "Sender": settings.np_sender,
        "SenderAddress": settings.np_sender_address,
        "ContactSender": settings.np_contact_sender,
        "SendersPhone": settings.np_sender_phone,
        "RecipientCityName": shipment.city,
        "RecipientAddressName": shipment.warehouse,
        "RecipientName": shipment.recipient_name,
        "RecipientType": "PrivatePerson",
        "RecipientsPhone": shipment.recipient_phone,
    }
    data = _call("InternetDocument", "save", props)
    if not data or "IntDocNumber" not in data[0]:
        raise ShippingError("Nova Poshta returned no waybill number")
    return str(data[0]["IntDocNumber"])


# ---------------- tracking ----------------
def track(shipment: Shipment, order_status: OrderStatus) -> dict:
    """Returns {"ttn", "status", "code"}. Real mode asks the carrier; mock mode follows our own order status."""
    if not shipment.ttn:
        return {"ttn": None, "status": "Відправлення ще не створено", "code": "0"}
    if settings.shipping_mode == "nova_poshta":
        data = _call("TrackingDocument", "getStatusDocuments",
                     {"Documents": [{"DocumentNumber": shipment.ttn, "Phone": shipment.recipient_phone}]})
        item = data[0] if data else {}
        return {"ttn": shipment.ttn, "status": item.get("Status", "Невідомо"), "code": str(item.get("StatusCode", ""))}
    if order_status == OrderStatus.delivered:
        return {"ttn": shipment.ttn, "status": "Відправлення отримано", "code": "9"}
    return {"ttn": shipment.ttn, "status": f"Прямує до міста {shipment.city}", "code": "5"}


def ensure_ttn(session, order: Order) -> str | None:
    """Create the waybill once, when the order ships. A carrier failure must not block the status change:
    it is written to the audit log and can be retried with POST /orders/{id}/shipment/ttn."""
    from app.services import audit  # local import: keeps this module importable without the DB layer

    shipment = order.shipment
    if shipment is None:
        return None
    if shipment.ttn:
        return shipment.ttn
    total = sum((i.qty * i.unit_price for i in order.items), Decimal(0))
    try:
        shipment.ttn = create_ttn(order, shipment, total)
    except ShippingError as exc:
        audit(session, "shipment.ttn_failed", {"order_id": order.id, "error": str(exc)})
        return None
    audit(session, "shipment.ttn_created", {"order_id": order.id, "ttn": shipment.ttn})
    return shipment.ttn
