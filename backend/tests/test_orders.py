from decimal import Decimal


def _order(client, customer_id, items, **extra):
    return client.post("/orders", json={"customer_id": customer_id, "items": items, **extra})


def test_order_snapshots_price_and_total(client, make_product, make_customer):
    p = make_product(price="100.00")
    c = make_customer()
    r = _order(client, c["id"], [{"product_id": p["id"], "qty": "3"}])
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "new"
    assert Decimal(body["total"]) == 300
    client.patch(f"/products/{p['id']}", json={"price": "999"})
    assert Decimal(client.get(f"/orders/{body['id']}").json()["items"][0]["unit_price"]) == 100


def test_order_validation(client, make_product, make_customer):
    p = make_product()
    c = make_customer()
    item = {"product_id": p["id"], "qty": "1"}
    assert _order(client, c["id"], []).status_code == 422
    assert _order(client, c["id"], [item, item]).status_code == 422
    assert _order(client, c["id"], [{"product_id": p["id"], "qty": "0"}]).status_code == 422
    assert _order(client, c["id"], [item], source="hacker").status_code == 422
    assert _order(client, 999, [item]).status_code == 404
    assert _order(client, c["id"], [{"product_id": 999, "qty": "1"}]).status_code == 404


def test_status_flow_and_invalid_transitions(client, make_product, make_customer):
    p = make_product(stock="10")
    o = _order(client, make_customer()["id"], [{"product_id": p["id"], "qty": "2"}]).json()
    url = f"/orders/{o['id']}/status"
    assert client.post(url, json={"status": "shipped"}).status_code == 409  # cannot skip steps
    for st in ["confirmed", "in_production", "shipped", "delivered"]:
        assert client.post(url, json={"status": st}).status_code == 200
    assert client.post(url, json={"status": "cancelled"}).status_code == 409  # final state
    assert client.post(url, json={"status": "nonsense"}).status_code == 422


def test_shipping_deducts_stock_and_journals(client, make_product, make_customer):
    p = make_product(stock="10")
    o = _order(client, make_customer()["id"], [{"product_id": p["id"], "qty": "4"}]).json()
    for st in ["confirmed", "in_production", "shipped"]:
        client.post(f"/orders/{o['id']}/status", json={"status": st})
    assert Decimal(client.get(f"/products/{p['id']}").json()["stock_qty"]) == 6
    moves = client.get("/stock-movements", params={"product_id": p["id"]}).json()
    assert moves[0]["reason"] == "sale" and moves[0]["ref"] == f"order:{o['id']}"


def test_shipping_without_stock_fails_and_changes_nothing(client, make_product, make_customer):
    p = make_product(stock="1")
    o = _order(client, make_customer()["id"], [{"product_id": p["id"], "qty": "5"}]).json()
    for st in ["confirmed", "in_production"]:
        client.post(f"/orders/{o['id']}/status", json={"status": st})
    assert client.post(f"/orders/{o['id']}/status", json={"status": "shipped"}).status_code == 409
    assert client.get(f"/orders/{o['id']}").json()["status"] == "in_production"
    assert Decimal(client.get(f"/products/{p['id']}").json()["stock_qty"]) == 1


def test_cancel_before_shipping_keeps_stock(client, make_product, make_customer):
    p = make_product(stock="10")
    o = _order(client, make_customer()["id"], [{"product_id": p["id"], "qty": "4"}]).json()
    assert client.post(f"/orders/{o['id']}/status", json={"status": "cancelled"}).status_code == 200
    assert Decimal(client.get(f"/products/{p['id']}").json()["stock_qty"]) == 10


def test_order_filters(client, make_product, make_customer):
    p = make_product()
    c = make_customer()
    _order(client, c["id"], [{"product_id": p["id"], "qty": "1"}])
    assert len(client.get("/orders", params={"status": "new"}).json()) == 1
    assert client.get("/orders", params={"status": "delivered"}).json() == []


def test_audit_log_records_status_change(client, make_product, make_customer):
    p = make_product()
    o = _order(client, make_customer()["id"], [{"product_id": p["id"], "qty": "1"}]).json()
    client.post(f"/orders/{o['id']}/status", json={"status": "confirmed"})
    log = client.get("/audit-log", params={"action": "order.status"}).json()
    assert log[0]["payload"] == {"order_id": o["id"], "from": "new", "to": "confirmed"}
    assert log[0]["actor"] == "api"
