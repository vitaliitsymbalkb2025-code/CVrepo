import pytest

PROTECTED = ["/suppliers", "/raw-materials", "/products", "/customers", "/orders", "/batches",
             "/purchase-requests", "/stock-movements", "/audit-log"]


def test_health_is_public(anon):
    assert anon.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("path", PROTECTED)
def test_requires_api_key(anon, path):
    assert anon.get(path).status_code == 401


def test_wrong_key_rejected(anon):
    assert anon.get("/products", headers={"X-API-Key": "wrong"}).status_code == 401


def test_valid_key_accepted(client):
    assert client.get("/products").status_code == 200
