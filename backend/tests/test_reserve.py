"""Stock reservation: open orders reserve finished stock, shipping deducts it, cancelling releases it."""
from decimal import Decimal

import pytest

ORDER = {
    "name": "Test Buyer",
    "email": "buyer@example.com",
    "phone": "+380501112233",
    "city": "Львів",
    "warehouse": "Відділення №1",
    "items": [{"sku": "AUR-A", "qty": 1}],
}


@pytest.fixture
def aurora(client):
    def _make(sku="AUR-A", price="195.00", stock="0"):
        r = client.post("/products", json={"sku": sku, "line": "Aurora (new line)", "name": "Aurora test",
                                           "price": price, "stock_qty": stock})
        assert r.status_code == 201, r.text
        return r.json()

    return _make


def place(anon, **over):
    r = anon.post("/public/orders", json={**ORDER, **over})
    assert r.status_code == 201, r.text
    return r.json()


def _order(client, customer_id, product_id, qty):
    r = client.post("/orders", json={"customer_id": customer_id, "items": [{"product_id": product_id, "qty": str(qty)}]})
    assert r.status_code == 201, r.text
    return r.json()


def _product(client, pid):
    return client.get(f"/products/{pid}").json()


def _move(client, order_id, *statuses):
    for st in statuses:
        r = client.post(f"/orders/{order_id}/status", json={"status": st})
        assert r.status_code == 200, r.text


def test_open_order_reserves_but_does_not_deduct(client, make_product, make_customer):
    p = make_product(stock="5")
    o = _order(client, make_customer()["id"], p["id"], 2)
    got = _product(client, p["id"])
    assert (Decimal(got["stock_qty"]), Decimal(got["reserved_qty"]), Decimal(got["available_qty"])) == (5, 2, 3)
    _move(client, o["id"], "confirmed", "in_production")
    assert Decimal(_product(client, p["id"])["reserved_qty"]) == 2  # still reserved while in production


def test_shipping_converts_reservation_into_deduction(client, make_product, make_customer):
    p = make_product(stock="5")
    o = _order(client, make_customer()["id"], p["id"], 2)
    _move(client, o["id"], "confirmed", "in_production", "shipped")
    got = _product(client, p["id"])
    assert (Decimal(got["stock_qty"]), Decimal(got["reserved_qty"]), Decimal(got["available_qty"])) == (3, 0, 3)


def test_cancel_releases_reservation(client, make_product, make_customer):
    p = make_product(stock="5")
    o = _order(client, make_customer()["id"], p["id"], 4)
    assert Decimal(_product(client, p["id"])["available_qty"]) == 1
    _move(client, o["id"], "cancelled")
    got = _product(client, p["id"])
    assert (Decimal(got["stock_qty"]), Decimal(got["available_qty"])) == (5, 5)


def test_oversold_shows_what_to_produce(client, make_product, make_customer):
    p = make_product(stock="1")
    c = make_customer()["id"]
    _order(client, c, p["id"], 1)
    _order(client, c, p["id"], 3)
    got = _product(client, p["id"])
    assert (Decimal(got["available_qty"]), Decimal(got["to_produce_qty"])) == (0, 3)


def test_shipping_without_stock_gives_actionable_message(client, make_product, make_customer):
    p = make_product(stock="0")
    o = _order(client, make_customer()["id"], p["id"], 1)
    _move(client, o["id"], "confirmed", "in_production")
    r = client.post(f"/orders/{o['id']}/status", json={"status": "shipped"})
    assert r.status_code == 409
    assert "Створіть партію" in r.json()["detail"]


def test_site_availability_excludes_reserved(anon, client, aurora, make_customer):
    p = aurora("AUR-A", stock="1")
    in_stock = lambda: anon.get("/public/products").json()[0]["in_stock"]  # noqa: E731
    assert in_stock()
    place(anon, items=[{"sku": "AUR-A", "qty": 1}])  # the last unit is now promised
    assert not in_stock()
    feed = anon.get("/public/feeds/prom.yml").text
    assert 'available="false"' in feed and "<stock_quantity>0</stock_quantity>" in feed
    assert Decimal(_product(client, p["id"])["stock_qty"]) == 1  # not deducted until shipped


def test_feasibility_does_not_count_reserved_stock_twice(client, make_product, make_material, make_customer):
    sugar = make_material("Sugar", stock="100", min_stock="0", price="1")
    p = make_product(stock="5", recipe=[{"raw_material_id": sugar["id"], "qty_per_unit": "1"}])
    c = make_customer()["id"]
    first = _order(client, c, p["id"], 5)  # takes all finished stock
    second = _order(client, c, p["id"], 2)
    one = client.get(f"/reports/feasibility/order/{first['id']}").json()["lines"][0]
    two = client.get(f"/reports/feasibility/order/{second['id']}").json()["lines"][0]
    assert Decimal(one["from_finished_stock"]) == 5 and Decimal(one["to_produce"]) == 0
    assert Decimal(two["from_finished_stock"]) == 0 and Decimal(two["to_produce"]) == 2  # earlier order has priority
    stock = client.get("/reports/stock").json()["products"][0]
    assert stock["reserved_for_open_orders"] == "7" and stock["available"] == "0" and stock["to_produce"] == "2"


# ---------------- unpaid orders, cancellation of paid orders ----------------
def _age(order_id, minutes):
    """Pretend the order was created `minutes` ago."""
    from sqlalchemy import text

    from app.db import engine

    with engine.begin() as conn:
        conn.execute(text("UPDATE orders SET created_at = now() - make_interval(mins => :m) WHERE id = :i"),
                     {"m": minutes, "i": order_id})


def _pay(anon, order, outcome="success"):
    payment_id = anon.get(f"/public/orders/{order['order_id']}", params={"t": order["token"]}).json()
    assert payment_id
    pid = int(order["checkout"]["url"].split("/pay/")[1].split("?")[0])
    r = anon.post(f"/public/payments/{pid}/simulate", params={"t": order["token"], "outcome": outcome})
    assert r.status_code == 200, r.text


def test_unpaid_website_order_expires_and_releases_stock(anon, client, aurora):
    p = aurora("AUR-A", stock="1")
    o = place(anon)
    assert Decimal(_product(client, p["id"])["available_qty"]) == 0
    _age(o["order_id"], 500)
    assert anon.get("/public/products").json()[0]["in_stock"]  # the listing expires stale orders first
    assert client.get(f"/orders/{o['order_id']}").json()["status"] == "cancelled"
    assert Decimal(_product(client, p["id"])["available_qty"]) == 1


def test_paid_website_order_never_expires(anon, client, aurora):
    aurora("AUR-A", stock="1")
    o = place(anon)
    _pay(anon, o)
    _age(o["order_id"], 5000)
    anon.get("/public/products")
    assert client.get(f"/orders/{o['order_id']}").json()["status"] == "confirmed"


def test_cancelling_paid_order_flags_refund(anon, client, aurora):
    aurora("AUR-A", stock="1")
    o = place(anon)
    _pay(anon, o)
    _move(client, o["order_id"], "cancelled")
    pays = client.get(f"/orders/{o['order_id']}").json()["payments"]
    assert [x["status"] for x in pays] == ["refund_needed"]
    assert client.get("/audit-log", params={"action": "order.cancelled_paid"}).json()


def test_payment_after_cancel_does_not_resurrect_order(anon, client, aurora):
    aurora("AUR-A", stock="1")
    o = place(anon)
    _move(client, o["order_id"], "cancelled")
    _pay(anon, o)  # a late callback from the provider
    order = client.get(f"/orders/{o['order_id']}").json()
    assert order["status"] == "cancelled" and order["payments"][0]["status"] == "refund_needed"
