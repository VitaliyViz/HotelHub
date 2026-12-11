from uuid import uuid4

from app.api.booking_schemas import BookingResponse
from test_booking_api import authorization, booking_env


def test_admin_booking_read_access_and_filters(booking_env):
    client, _, ids, body = booking_env
    customer = authorization(ids["user"])
    admin = authorization(ids["admin"])
    created = client.post("/api/v1/bookings", headers=customer, json=body).json()
    path = "/api/v1/admin/bookings"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=customer).status_code == 403
    assert client.get(f"{path}/{created['id']}", headers=customer).status_code == 403
    detail = client.get(f"{path}/{created['id']}", headers=admin)
    assert detail.status_code == 200
    assert BookingResponse.model_validate(detail.json()) == BookingResponse.model_validate(created)
    response = client.get(path, headers=admin, params={"room_id": str(ids["room"]), "customer_id": str(ids["user"]), "status": "Pending", "page_size": 1})
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert BookingResponse.model_validate(response.json()["items"][0]) == BookingResponse.model_validate(created)
    assert client.get(path, headers=admin, params={"room_id": str(ids["room"]), "page": 2, "page_size": 1}).json()["items"] == []
    assert client.get(path, headers=admin, params={"customer_id": str(uuid4())}).json()["total"] == 0
    assert client.get(path, headers=admin, params={"status": "invalid"}).status_code == 422
    assert client.get(path, headers=admin, params={"room_id": "invalid"}).status_code == 422
    assert client.get(path, headers=admin, params={"unknown": "1"}).status_code == 400
    assert client.get(f"{path}/{uuid4()}", headers=admin).status_code == 404
