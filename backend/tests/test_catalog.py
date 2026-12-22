from decimal import Decimal


def test_create_material_writes_opening_movement(client, make_material):
    m = make_material(stock="50")
    moves = client.get("/stock-movements", params={"raw_material_id": m["id"]}).json()
    assert len(moves) == 1
    assert Decimal(moves[0]["delta"]) == 50
    assert moves[0]["reason"] == "opening_balance"


def test_duplicate_material_name_conflict(client, make_material):
    make_material(name="Gelatin")
    r = client.post("/raw-materials", json={"name": "Gelatin", "unit": "kg", "unit_price": "1"})
    assert r.status_code == 409


def test_validation_rejects_bad_input(client):
    base = {"name": "X", "unit": "kg", "unit_price": "1"}
    assert client.post("/raw-materials", json={**base, "unit_price": "-1"}).status_code == 422
    assert client.post("/raw-materials", json={**base, "stock_qty": "-5"}).status_code == 422
    assert client.post("/raw-materials", json={**base, "evil": 1}).status_code == 422
    assert client.post("/raw-materials", json={**base, "unit_price": "1.234"}).status_code == 422


def test_unknown_supplier_is_404(client):
    r = client.post("/raw-materials", json={"name": "X", "unit": "kg", "unit_price": "1", "supplier_id": 999})
    assert r.status_code == 404


def test_adjust_updates_stock_and_journal(client, make_material):
    m = make_material(stock="10")
    r = client.post(f"/raw-materials/{m['id']}/adjust", json={"delta": "-4", "reason": "write_off"})
    assert r.status_code == 200
    assert Decimal(r.json()["stock_qty"]) == 6
    moves = client.get("/stock-movements", params={"raw_material_id": m["id"]}).json()
    assert Decimal(moves[0]["delta"]) == -4 and moves[0]["reason"] == "write_off"


def test_adjust_cannot_go_negative(client, make_material):
    m = make_material(stock="3")
    assert client.post(f"/raw-materials/{m['id']}/adjust", json={"delta": "-4"}).status_code == 409
    assert Decimal(client.get(f"/raw-materials/{m['id']}").json()["stock_qty"]) == 3


def test_zero_delta_rejected(client, make_material):
    m = make_material()
    assert client.post(f"/raw-materials/{m['id']}/adjust", json={"delta": "0"}).status_code == 422


def test_patch_cannot_change_stock_directly(client, make_material):
    m = make_material(stock="10")
    assert client.patch(f"/raw-materials/{m['id']}", json={"stock_qty": "999"}).status_code == 422


def test_patch_null_on_required_field_rejected(client, make_material):
    m = make_material()
    assert client.patch(f"/raw-materials/{m['id']}", json={"unit_price": None}).status_code == 422


def test_low_stock_filter(client, make_material):
    make_material(name="Low", stock="1", min_stock="5")
    make_material(name="Ok", stock="50", min_stock="5")
    names = [m["name"] for m in client.get("/raw-materials", params={"low_stock": True}).json()]
    assert names == ["Low"]


def test_pagination_limit_is_bounded(client):
    assert client.get("/products", params={"limit": 1000}).status_code == 422


def test_recipe_replace_and_validation(client, make_material, make_product):
    a, b = make_material(name="A"), make_material(name="B")
    p = make_product(recipe=[{"raw_material_id": a["id"], "qty_per_unit": "0.5"}])
    assert len(p["recipe"]) == 1
    r = client.put(f"/products/{p['id']}/recipe", json=[{"raw_material_id": b["id"], "qty_per_unit": "1.25"}])
    assert [i["raw_material_id"] for i in r.json()["recipe"]] == [b["id"]]
    dup = [{"raw_material_id": a["id"], "qty_per_unit": "1"}] * 2
    assert client.put(f"/products/{p['id']}/recipe", json=dup).status_code == 422
    assert client.put(f"/products/{p['id']}/recipe", json=[{"raw_material_id": 999, "qty_per_unit": "1"}]).status_code == 404
    assert client.put(f"/products/{p['id']}/recipe", json=[{"raw_material_id": a["id"], "qty_per_unit": "0"}]).status_code == 422


def test_duplicate_sku_conflict_and_sku_format(client, make_product):
    make_product(sku="DUP-1")
    body = {"sku": "DUP-1", "line": "L", "name": "N", "price": "1"}
    assert client.post("/products", json=body).status_code == 409
    assert client.post("/products", json={**body, "sku": "bad sku!"}).status_code == 422


def test_delete_supplier_in_use_is_conflict(client):
    s = client.post("/suppliers", json={"name": "Sup"}).json()
    client.post("/raw-materials", json={"name": "M", "unit": "kg", "unit_price": "1", "supplier_id": s["id"]})
    assert client.delete(f"/suppliers/{s['id']}").status_code == 409


def test_delete_unused_supplier(client):
    s = client.post("/suppliers", json={"name": "Lonely"}).json()
    assert client.delete(f"/suppliers/{s['id']}").status_code == 204
    assert client.get(f"/suppliers/{s['id']}").status_code == 404


def test_set_absolute_stock_journals_the_difference(client, make_material):
    m = make_material(stock="10")
    r = client.post(f"/raw-materials/{m['id']}/adjust", json={"set_qty": "7.5", "expected_qty": "10"})
    assert r.status_code == 200 and r.json()["stock_qty"] == "7.500"
    move = client.get("/stock-movements", params={"raw_material_id": m["id"]}).json()[0]
    assert move["delta"] == "-2.500" and move["reason"] == "adjustment"


def test_set_stock_rejected_if_stock_changed_meanwhile(client, make_material):
    m = make_material(stock="10")
    client.post(f"/raw-materials/{m['id']}/adjust", json={"delta": "-3"})  # someone else changed it
    r = client.post(f"/raw-materials/{m['id']}/adjust", json={"set_qty": "20", "expected_qty": "10"})
    assert r.status_code == 409 and "змінився" in r.json()["detail"]
    assert client.get(f"/raw-materials/{m['id']}").json()["stock_qty"] == "7.000"


def test_set_stock_same_value_is_a_noop_and_input_is_validated(client, make_material):
    m = make_material(stock="10")
    url = f"/raw-materials/{m['id']}/adjust"
    assert client.post(url, json={"set_qty": "10", "expected_qty": "10"}).status_code == 200
    assert client.get("/stock-movements", params={"raw_material_id": m["id"]}).json()[0]["reason"] == "opening_balance"
    assert client.post(url, json={"set_qty": "5"}).status_code == 422  # expected_qty is required
    assert client.post(url, json={"set_qty": "-1", "expected_qty": "10"}).status_code == 422
    assert client.post(url, json={"set_qty": "5", "expected_qty": "10", "delta": "1"}).status_code == 422
