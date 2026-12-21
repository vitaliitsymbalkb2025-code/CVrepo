"""Test setup: a separate PostgreSQL database '<name>_test' on the same server.

The real database is never touched: DATABASE_URL is rewritten BEFORE the app is imported.
"""
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

_real_url = make_url(os.environ["DATABASE_URL"])
_test_db = f"{_real_url.database}_test"
_test_url = _real_url.set(database=_test_db)

os.environ["DATABASE_URL"] = _test_url.render_as_string(hide_password=False)
os.environ["API_ADMIN_TOKEN"] = "test-token-0123456789abcdef"

# create the test database if missing (CREATE DATABASE needs autocommit)
_admin = create_engine(_real_url.render_as_string(hide_password=False), isolation_level="AUTOCOMMIT")
with _admin.connect() as conn:
    exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": _test_db}).scalar()
    if not exists:
        conn.execute(text(f'CREATE DATABASE "{_test_db}"'))
_admin.dispose()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

HEADERS = {"X-API-Key": "test-token-0123456789abcdef"}


@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def _clean_tables():
    yield
    names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    from app import ratelimit

    ratelimit.reset()
    yield


@pytest.fixture
def client():
    with TestClient(app, headers=HEADERS) as c:
        yield c


@pytest.fixture
def anon():
    with TestClient(app) as c:
        yield c


# ---- helpers to build data through the API ----
@pytest.fixture
def make_material(client):
    def _make(name="Sugar", stock="100", min_stock="10", price="10.00", unit="kg"):
        r = client.post(
            "/raw-materials",
            json={"name": name, "unit": unit, "stock_qty": stock, "min_stock": min_stock, "unit_price": price},
        )
        assert r.status_code == 201, r.text
        return r.json()

    return _make


@pytest.fixture
def make_product(client):
    def _make(sku="MST-1", price="100.00", stock="0", recipe=None):
        r = client.post(
            "/products", json={"sku": sku, "line": "Mastic", "name": f"Product {sku}", "price": price, "stock_qty": stock}
        )
        assert r.status_code == 201, r.text
        product = r.json()
        if recipe:
            r = client.put(f"/products/{product['id']}/recipe", json=recipe)
            assert r.status_code == 200, r.text
            product = r.json()
        return product

    return _make


@pytest.fixture
def make_customer(client):
    def _make(name="Test Cake Studio"):
        r = client.post("/customers", json={"name": name, "type": "confectioner"})
        assert r.status_code == 201, r.text
        return r.json()

    return _make
