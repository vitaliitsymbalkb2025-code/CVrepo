"""Public site API: validation, server-side prices, signed payment callbacks, TTN, tracking, feed."""
import base64
import json
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

import pytest

from app import payments, shipping
from app.config import settings

ORDER = {
    "name": "Test Buyer",
    "email": "buyer@example.com",
    "phone": "+380501112233",
    "city": "Львів",
    "warehouse": "Відділення №1",
    "items": [{"sku": "AUR-A", "qty": 2}],
}


@pytest.fixture
def aurora(client):
    def _make(sku="AUR-A", price="195.00", stock="0", name="Aurora test", line="Aurora (new line)"):
        r = client.post("/products", json={"sku": sku, "line": line, "name": name, "price": price, "stock_qty": stock})
        assert r.status_code == 201, r.text
        return r.json()

    return _make


def place(anon, **over):
    r = anon.post("/public/orders", json={**ORDER, **over})
    assert r.status_code == 201, r.text
    return r.json()


# ---------------- catalog ----------------
def test_products_lists_only_the_site_line(anon, aurora):
    aurora("AUR-A")
    aurora("OTHER-1", line="Mastic")
    r = anon.get("/public/products")
    assert [p["sku"] for p in r.json()] == ["AUR-A"]
    assert "stock_qty" not in r.json()[0]  # internal numbers are not exposed


def test_admin_routes_are_not_public(anon):
    assert anon.get("/orders").status_code == 401
    assert anon.get("/customers").status_code == 401


# ---------------- creating an order ----------------
def test_order_total_comes_from_database(anon, client, aurora):
    aurora("AUR-A", price="195.00")
    body = place(anon)
    assert body["total"] == 390.0
    assert body["checkout"]["mode"] == "mock"
    order = client.get(f"/orders/{body['order_id']}").json()
    assert order["source"] == "website" and order["status"] == "new" and order["total"] == "390.00"
    customer = client.get(f"/customers/{order['customer_id']}").json()
    assert customer["type"] == "website" and customer["email"] == "buyer@example.com"


def test_client_cannot_set_price_or_unknown_fields(anon, aurora):
    aurora()
    bad_item = {**ORDER, "items": [{"sku": "AUR-A", "qty": 1, "price": 1}]}
    assert anon.post("/public/orders", json=bad_item).status_code == 422
    assert anon.post("/public/orders", json={**ORDER, "status": "delivered"}).status_code == 422


@pytest.mark.parametrize(
    "patch",
    [
        {"phone": "abc"},
        {"email": "not-an-email"},
        {"name": "x"},
        {"items": []},
        {"items": [{"sku": "AUR-A", "qty": 0}]},
        {"items": [{"sku": "AUR-A", "qty": 1000}]},
        {"items": [{"sku": "aur-a", "qty": 1}]},
        {"note": "x" * 501},
    ],
)
def test_order_validation(anon, aurora, patch):
    aurora()
    assert anon.post("/public/orders", json={**ORDER, **patch}).status_code == 422


def test_unknown_and_other_line_products_are_rejected(anon, aurora):
    aurora("OTHER-1", line="Mastic")
    r = anon.post("/public/orders", json={**ORDER, "items": [{"sku": "OTHER-1", "qty": 1}]})
    assert r.status_code == 404  # products outside the site line cannot be bought through the site
    assert anon.post("/public/orders", json={**ORDER, "items": [{"sku": "NOPE", "qty": 1}]}).status_code == 404


def test_duplicate_items_rejected(anon, aurora):
    aurora()
    items = [{"sku": "AUR-A", "qty": 1}, {"sku": "AUR-A", "qty": 2}]
    assert anon.post("/public/orders", json={**ORDER, "items": items}).status_code == 409


def test_order_creation_is_rate_limited(anon, aurora):
    aurora()
    for _ in range(settings.public_orders_per_window):
        assert anon.post("/public/orders", json=ORDER).status_code == 201
    r = anon.post("/public/orders", json=ORDER)
    assert r.status_code == 429 and "Retry-After" in r.headers


# ---------------- viewing an order ----------------
def test_order_view_needs_the_secret_token(anon, aurora):
    aurora()
    o = place(anon)
    ok = anon.get(f"/public/orders/{o['order_id']}", params={"t": o["token"]})
    assert ok.status_code == 200 and ok.json()["payment"] == "pending"
    assert anon.get(f"/public/orders/{o['order_id']}", params={"t": "x" * 24}).status_code == 404
    assert anon.get(f"/public/orders/{o['order_id']}").status_code == 422
    assert anon.get(f"/public/orders/9999", params={"t": o["token"]}).status_code == 404


# ---------------- payments ----------------
def test_mock_payment_success_confirms_order(anon, aurora):
    aurora()
    o = place(anon)
    pay_id = int(o["checkout"]["url"].split("/pay/")[1].split("?")[0])
    r = anon.post(f"/public/payments/{pay_id}/simulate", params={"t": o["token"], "outcome": "success"})
    assert r.json()["payment"] == "paid"
    view = anon.get(f"/public/orders/{o['order_id']}", params={"t": o["token"]}).json()
    assert view["status"] == "confirmed" and view["payment"] == "paid"
    # a second callback does not break anything (providers retry)
    r = anon.post(f"/public/payments/{pay_id}/simulate", params={"t": o["token"], "outcome": "failure"})
    assert r.json()["payment"] == "paid"


def test_mock_payment_failure_then_retry(anon, aurora):
    aurora()
    o = place(anon)
    pay_id = int(o["checkout"]["url"].split("/pay/")[1].split("?")[0])
    anon.post(f"/public/payments/{pay_id}/simulate", params={"t": o["token"], "outcome": "failure"})
    view = anon.get(f"/public/orders/{o['order_id']}", params={"t": o["token"]}).json()
    assert view["status"] == "new" and view["payment"] == "failed"
    retry = anon.post(f"/public/orders/{o['order_id']}/payment", params={"t": o["token"]})
    assert retry.status_code == 200 and retry.json()["checkout"]["mode"] == "mock"


def test_simulate_requires_the_order_token(anon, aurora):
    aurora()
    o = place(anon)
    pay_id = int(o["checkout"]["url"].split("/pay/")[1].split("?")[0])
    r = anon.post(f"/public/payments/{pay_id}/simulate", params={"t": "y" * 24, "outcome": "success"})
    assert r.status_code == 404


def _signed(payment_ref, amount, status="sandbox"):
    data = payments.encode({"order_id": payment_ref, "status": status, "amount": amount, "currency": "UAH"})
    return data, payments.sign(data)


def _webhook(anon, data, signature):
    return anon.post("/webhooks/liqpay", content=urlencode({"data": data, "signature": signature}),
                     headers={"Content-Type": "application/x-www-form-urlencoded"})


def test_webhook_with_valid_signature_marks_paid(anon, aurora):
    aurora()
    o = place(anon)
    data, sig = _signed(f"ord{o['order_id']}-pay1", 390.0)  # first payment in an empty test database
    assert _webhook(anon, data, sig).status_code == 200
    assert anon.get(f"/public/orders/{o['order_id']}", params={"t": o["token"]}).json()["status"] == "confirmed"


def test_webhook_rejects_bad_signature(anon, aurora):
    aurora()
    o = place(anon)
    data, _ = _signed(f"ord{o['order_id']}-pay1", 390.0)
    assert _webhook(anon, data, "AAAA").status_code == 403
    # a forged payload re-using a signature of different data
    other, sig = _signed(f"ord{o['order_id']}-pay1", 1.0)
    assert _webhook(anon, data, sig).status_code == 403
    assert anon.get(f"/public/orders/{o['order_id']}", params={"t": o["token"]}).json()["status"] == "new"


def test_webhook_rejects_wrong_amount_even_if_signed(anon, aurora):
    aurora()
    o = place(anon)
    data, sig = _signed(f"ord{o['order_id']}-pay1", 1.0)
    assert _webhook(anon, data, sig).status_code == 422
    assert anon.get(f"/public/orders/{o['order_id']}", params={"t": o["token"]}).json()["payment"] == "pending"


def test_webhook_rejects_garbage(anon):
    assert anon.post("/webhooks/liqpay", content="nonsense").status_code == 422
    data = base64.b64encode(b"not json").decode()
    assert _webhook(anon, data, payments.sign(data)).status_code == 422


def test_admin_order_card_has_delivery_and_payment(anon, client, aurora):
    aurora()
    o = place(anon)
    card = client.get(f"/orders/{o['order_id']}").json()
    assert card["shipment"]["city"] == "Львів" and card["shipment"]["ttn"] is None
    assert card["payments"][0]["status"] == "pending" and card["payments"][0]["provider"] == "mock"
    # manual orders have neither
    cust = client.post("/customers", json={"name": "Manual", "type": "shop"}).json()
    p = client.get("/products").json()[0]
    m = client.post("/orders", json={"customer_id": cust["id"], "items": [{"product_id": p["id"], "qty": 1}]}).json()
    assert m["shipment"] is None and m["payments"] == []


# ---------------- delivery ----------------
def test_shipping_lookup_mock(anon):
    assert "Львів" in anon.get("/public/shipping/cities", params={"q": "ль"}).json()
    ws = anon.get("/public/shipping/warehouses", params={"city": "Львів"}).json()
    assert len(ws) >= 5
    assert anon.get("/public/shipping/cities", params={"q": "a"}).status_code == 422


def test_ttn_created_when_order_ships_and_tracking(anon, client, aurora):
    p = aurora(stock="10")
    o = place(anon)
    oid = o["order_id"]
    for st in ("confirmed", "in_production", "shipped"):
        assert client.post(f"/orders/{oid}/status", json={"status": st}).status_code == 200
    view = anon.get(f"/public/orders/{oid}", params={"t": o["token"]}).json()
    assert view["shipment"]["ttn"] and view["shipment"]["ttn"].startswith("20450")
    tr = anon.get(f"/public/orders/{oid}/tracking", params={"t": o["token"]}).json()
    assert tr["code"] == "5" and tr["ttn"] == view["shipment"]["ttn"]
    client.post(f"/orders/{oid}/status", json={"status": "delivered"})
    assert anon.get(f"/public/orders/{oid}/tracking", params={"t": o["token"]}).json()["code"] == "9"
    assert client.get(f"/products/{p['id']}").json()["stock_qty"] == "8.000"
    actions = [a["action"] for a in client.get("/audit-log").json()]
    assert "shipment.ttn_created" in actions and "order.create" in actions


def test_carrier_outage_does_not_block_shipping(anon, client, aurora, monkeypatch):
    aurora(stock="10")
    o = place(anon)
    oid = o["order_id"]

    def boom(*a, **k):
        raise shipping.ShippingError("down")

    monkeypatch.setattr(shipping, "create_ttn", boom)
    for st in ("confirmed", "in_production", "shipped"):
        assert client.post(f"/orders/{oid}/status", json={"status": st}).status_code == 200
    assert anon.get(f"/public/orders/{oid}", params={"t": o["token"]}).json()["shipment"]["ttn"] is None
    monkeypatch.undo()
    r = client.post(f"/orders/{oid}/shipment/ttn")  # manual retry
    assert r.status_code == 200 and r.json()["ttn"]


def test_ttn_endpoint_refuses_unshipped_order(anon, client, aurora):
    aurora()
    o = place(anon)
    assert client.post(f"/orders/{o['order_id']}/shipment/ttn").status_code == 409


def test_ttn_endpoint_requires_key(anon):
    assert anon.post("/orders/1/shipment/ttn").status_code == 401


def test_live_nova_poshta_request_shape(monkeypatch):
    sent = {}

    def fake_post(url, json, timeout):
        sent.update(json)

        class R:
            def raise_for_status(self): ...
            def json(self):
                return {"success": True, "data": [{"Status": "Прибув", "StatusCode": "7"}]}

        return R()

    monkeypatch.setattr(settings, "shipping_mode", "nova_poshta")
    monkeypatch.setattr(settings, "np_api_key", "k")
    monkeypatch.setattr(shipping.httpx, "post", fake_post)

    class S:
        ttn = "20450000000001"
        recipient_phone = "+380501112233"
        city = "Львів"

    out = shipping.track(S(), None)
    assert sent["modelName"] == "TrackingDocument" and sent["calledMethod"] == "getStatusDocuments"
    assert sent["methodProperties"]["Documents"][0]["DocumentNumber"] == "20450000000001"
    assert out == {"ttn": "20450000000001", "status": "Прибув", "code": "7"}


# ---------------- Prom.ua feed ----------------
def test_prom_feed_is_valid_xml_and_escaped(anon, aurora):
    aurora("AUR-A", name="Mastic <rose> & \"pearl\"", stock="3")
    aurora("AUR-B", stock="0")
    aurora("OTHER-1", line="Mastic")
    r = anon.get("/public/feeds/prom.yml")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    root = ET.fromstring(r.content)
    offers = {o.get("id"): o for o in root.iter("offer")}
    assert set(offers) == {"AUR-A", "AUR-B"}
    assert offers["AUR-A"].get("available") == "true" and offers["AUR-B"].get("available") == "false"
    assert offers["AUR-A"].find("name").text == 'Mastic <rose> & "pearl"'
    assert offers["AUR-A"].find("price").text == "195.00"
