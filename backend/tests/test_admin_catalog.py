from uuid import uuid4

import pytest

from test_booking_api import authorization, booking_env


@pytest.mark.parametrize("resource,payload,price", [
    ("room-categories", {"name": "test", "description": "Category", "base_nightly_rate": "12.50"}, "base_nightly_rate"),
    ("services", {"type": "spa", "description": "Service", "unit_price": "12.50", "is_active": False}, "unit_price"),
])
def test_admin_crud(booking_env, resource, payload, price):
    client, _, ids, _ = booking_env
    admin, customer = authorization(ids["admin"]), authorization(ids["user"])
    path = f"/api/v1/admin/{resource}"
    payload = {**payload, "description": uuid4().hex}
    if resource == "room-categories":
        payload["name"] = uuid4().hex
    assert client.get(path).status_code == 401
    assert client.get(path, headers=customer).status_code == 403
    assert client.post(path + "?unexpected=1", headers=admin, json=payload).status_code == 400
    assert client.post(path, headers=admin, json={**payload, price: 12.5}).status_code == 422
    created = client.post(path, headers=admin, json=payload)
    assert created.status_code == 201
    item = created.json()
    try:
        url = f"{path}/{item['id']}"
        assert client.get(url, headers=admin).json() == item
        assert client.patch(url + "?unexpected=1", headers=admin, json={price: "1.00"}).status_code == 400
        assert client.delete(url + "?unexpected=1", headers=admin).status_code == 400
        assert client.patch(url, headers=admin, json={}).status_code == 422
        assert client.patch(url, headers=admin, json={price: None}).status_code == 422
        assert client.patch(url, headers=admin, json={"unknown": True}).status_code == 422
        updated = client.patch(url, headers=admin, json={price: "20.00"})
        assert updated.status_code == 200 and updated.json()[price] == "20.00"
        assert client.get(path, headers=admin, params={"page_size": 100}).status_code == 200
        assert client.get(path, headers=admin, params={"unexpected": "x"}).status_code == 400
        if resource == "services":
            result = client.get(path, headers=admin, params={"is_active": False, "page_size": 100}).json()
            assert item["id"] in [entry["id"] for entry in result["items"]]
        else:
            assert client.post(path, headers=admin, json=payload).status_code == 409
        assert client.delete(url, headers=admin).status_code == 204
        assert client.get(url, headers=admin).status_code == 404
    finally:
        client.delete(f"{path}/{item['id']}", headers=admin)


def test_references_and_booking_snapshots(booking_env):
    client, _, ids, body = booking_env
    admin, customer = authorization(ids["admin"]), authorization(ids["user"])
    booking = client.post("/api/v1/bookings", headers=customer, json=body).json()
    category = f"/api/v1/admin/room-categories/{ids['category']}"
    service = f"/api/v1/admin/services/{ids['meal']}"
    assert client.delete(category, headers=admin).status_code == 409
    assert client.delete(service, headers=admin).status_code == 409
    assert client.patch(category, headers=admin, json={"base_nightly_rate": "777.00"}).status_code == 200
    assert client.patch(service, headers=admin, json={"unit_price": "888.00", "is_active": False}).status_code == 200
    stored = client.get(f"/api/v1/admin/bookings/{booking['id']}", headers=admin).json()
    assert stored["nightly_rates"] == booking["nightly_rates"]
    assert stored["services"] == booking["services"] and stored["total"] == booking["total"]
