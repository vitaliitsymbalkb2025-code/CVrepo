from decimal import Decimal


def _stock(client, kind, obj_id):
    return Decimal(client.get(f"/{kind}/{obj_id}").json()["stock_qty"])


def _batch(client, product_id, qty="10"):
    r = client.post("/batches", json={"product_id": product_id, "qty": qty})
    assert r.status_code == 201, r.text
    return r.json()


def _move(client, batch_id, status):
    return client.post(f"/batches/{batch_id}/status", json={"status": status})


def test_batch_done_consumes_raw_and_adds_product(client, make_material, make_product):
    sugar = make_material(name="Sugar", stock="100")
    jar = make_material(name="Jar", stock="50", unit="pcs")
    p = make_product(recipe=[
        {"raw_material_id": sugar["id"], "qty_per_unit": "0.7"},
        {"raw_material_id": jar["id"], "qty_per_unit": "1"},
    ])
    b = _batch(client, p["id"], "10")
    assert _move(client, b["id"], "in_progress").status_code == 200
    r = _move(client, b["id"], "done")
    assert r.status_code == 200 and r.json()["finished_at"] is not None
    assert _stock(client, "raw-materials", sugar["id"]) == 93
    assert _stock(client, "raw-materials", jar["id"]) == 40
    assert _stock(client, "products", p["id"]) == 10
    moves = client.get("/stock-movements", params={"product_id": p["id"]}).json()
    assert moves[0]["reason"] == "production_output" and moves[0]["ref"] == f"batch:{b['id']}"


def test_batch_without_enough_raw_is_atomic(client, make_material, make_product):
    sugar = make_material(name="Sugar", stock="100")
    scarce = make_material(name="Scarce", stock="1")
    p = make_product(recipe=[
        {"raw_material_id": sugar["id"], "qty_per_unit": "1"},
        {"raw_material_id": scarce["id"], "qty_per_unit": "1"},
    ])
    b = _batch(client, p["id"], "10")
    _move(client, b["id"], "in_progress")
    assert _move(client, b["id"], "done").status_code == 409
    # nothing changed, even for the material that was available
    assert _stock(client, "raw-materials", sugar["id"]) == 100
    assert _stock(client, "raw-materials", scarce["id"]) == 1
    assert _stock(client, "products", p["id"]) == 0
    assert client.get(f"/batches/{b['id']}").json()["status"] == "in_progress"


def test_batch_without_recipe_cannot_finish(client, make_product):
    p = make_product()
    b = _batch(client, p["id"])
    _move(client, b["id"], "in_progress")
    assert _move(client, b["id"], "done").status_code == 409


def test_batch_flow_rules(client, make_material, make_product):
    m = make_material()
    p = make_product(recipe=[{"raw_material_id": m["id"], "qty_per_unit": "1"}])
    b = _batch(client, p["id"], "1")
    assert _move(client, b["id"], "done").status_code == 409  # must start first
    _move(client, b["id"], "in_progress")
    _move(client, b["id"], "done")
    assert _move(client, b["id"], "done").status_code == 409  # no double booking
    assert _move(client, b["id"], "cancelled").status_code == 409
    assert _stock(client, "raw-materials", m["id"]) == 99


def test_batch_validation(client, make_product):
    p = make_product()
    assert client.post("/batches", json={"product_id": p["id"], "qty": "0"}).status_code == 422
    assert client.post("/batches", json={"product_id": 999, "qty": "1"}).status_code == 404


def test_purchase_received_adds_stock(client, make_material):
    m = make_material(stock="5")
    r = client.post("/purchase-requests", json={"raw_material_id": m["id"], "qty": "20"})
    assert r.status_code == 201 and r.json()["status"] == "draft"
    pid = r.json()["id"]
    url = f"/purchase-requests/{pid}/status"
    assert client.post(url, json={"status": "received"}).status_code == 409  # must be sent first
    assert client.post(url, json={"status": "sent"}).status_code == 200
    assert _stock(client, "raw-materials", m["id"]) == 5
    assert client.post(url, json={"status": "received"}).status_code == 200
    assert _stock(client, "raw-materials", m["id"]) == 25
    assert client.post(url, json={"status": "received"}).status_code == 409
    assert _stock(client, "raw-materials", m["id"]) == 25


def test_purchase_defaults_to_material_supplier(client):
    s = client.post("/suppliers", json={"name": "Sup"}).json()
    m = client.post("/raw-materials", json={"name": "M", "unit": "kg", "unit_price": "1", "supplier_id": s["id"]}).json()
    r = client.post("/purchase-requests", json={"raw_material_id": m["id"], "qty": "1"})
    assert r.json()["supplier_id"] == s["id"]


def test_purchase_validation(client, make_material):
    m = make_material()
    assert client.post("/purchase-requests", json={"raw_material_id": m["id"], "qty": "-1"}).status_code == 422
    assert client.post("/purchase-requests", json={"raw_material_id": 999, "qty": "1"}).status_code == 404
