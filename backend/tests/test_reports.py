from decimal import Decimal


def _setup(client, make_material, make_product, make_customer):
    sugar = make_material("Sugar", stock="10", min_stock="5", price="10")
    dye = make_material("Dye", stock="1", min_stock="0.5", price="100")
    p = make_product(
        "MST-1", price="100", stock="2",
        recipe=[{"raw_material_id": sugar["id"], "qty_per_unit": "1"}, {"raw_material_id": dye["id"], "qty_per_unit": "0.1"}],
    )
    c = make_customer()
    return sugar, dye, p, c


def test_feasibility_uses_finished_stock_first(client, make_material, make_product, make_customer):
    _, _, p, _ = _setup(client, make_material, make_product, make_customer)
    r = client.post("/reports/feasibility", json={"items": [{"product": "mst-1", "qty": "5"}]}).json()
    assert r["feasible"] is True  # 2 from stock, 3 to make -> 3 kg sugar, 0.3 dye
    assert r["lines"][0]["to_produce"] == "3"
    r = client.post("/reports/feasibility", json={"items": [{"product": "MST-1", "qty": "50"}]}).json()
    assert r["feasible"] is False
    assert {s["material"] for s in r["shortages"]} == {"Sugar", "Dye"}


def test_feasibility_unknown_product_and_validation(client):
    assert client.post("/reports/feasibility", json={"items": [{"product": "NOPE", "qty": "1"}]}).status_code == 404
    assert client.post("/reports/feasibility", json={"items": [{"product": "X", "qty": "-1"}]}).status_code == 422
    assert client.post("/reports/feasibility", json={"items": []}).status_code == 422


def test_purchase_suggestions_cover_open_orders_and_min_stock(client, make_material, make_product, make_customer):
    sugar, dye, p, c = _setup(client, make_material, make_product, make_customer)
    client.post("/orders", json={"customer_id": c["id"], "items": [{"product_id": p["id"], "qty": "12"}]})
    s = client.get("/reports/purchase-suggestions").json()
    by = {x["material"]: x for x in s["suggestions"]}
    # deficit 10 -> sugar need 10 + min 5 = 15, have 10 -> buy 5
    assert by["Sugar"]["suggest_qty"] == "5"
    # dye need 1.0 + min 0.5 = 1.5, have 1 -> 0.5 rounds up to 1
    assert by["Dye"]["suggest_qty"] == "1"
    # an incoming draft purchase removes the suggestion
    client.post("/purchase-requests", json={"raw_material_id": sugar["id"], "qty": "5"})
    s = client.get("/reports/purchase-suggestions").json()
    assert "Sugar" not in {x["material"] for x in s["suggestions"]}


def test_production_plan_limited_by_raw(client, make_material, make_product, make_customer):
    _, _, p, c = _setup(client, make_material, make_product, make_customer)
    client.post("/orders", json={"customer_id": c["id"], "items": [{"product_id": p["id"], "qty": "30"}]})
    plan = client.get("/reports/production-plan").json()
    # deficit 28; sugar allows 10, dye (1 kg / 0.1) allows 10 -> 10 units
    assert plan["batches"][0]["qty"] == "10"
    assert plan["cannot_cover"][0]["missing_qty"] == "18"


def test_sales_report(client, make_material, make_product, make_customer):
    _, _, p, c = _setup(client, make_material, make_product, make_customer)
    o = client.post("/orders", json={"customer_id": c["id"], "items": [{"product_id": p["id"], "qty": "2"}]}).json()
    r = client.get("/reports/sales").json()
    assert r["orders"] == 1 and Decimal(r["pipeline_value_open"]) == 200
    for st in ["confirmed", "in_production", "shipped"]:
        client.post(f"/orders/{o['id']}/status", json={"status": st})
    r = client.get("/reports/sales").json()
    assert Decimal(r["revenue_shipped_or_delivered"]) == 200


def test_reports_require_key(anon):
    assert anon.get("/reports/stock").status_code == 401


def test_agent_can_write_audit(client, anon):
    body = {"actor": "agent:cli", "action": "agent.read.get_stock", "payload": {"q": "x"}, "confirmed": None}
    assert client.post("/audit-log", json=body).status_code == 201
    assert anon.post("/audit-log", json=body).status_code == 401
    assert client.post("/audit-log", json={**body, "action": "DROP TABLE;"}).status_code == 422
    assert client.get("/audit-log").json()[0]["actor"] == "agent:cli"
