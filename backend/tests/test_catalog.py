from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.dependencies import get_session
from app.config import settings
from app.infrastructure.models import AdditionalService, Amenity, Booking, Room, RoomAmenity, RoomCategory, User
from app.main import app


@pytest.fixture
def catalog():
    if not settings.test_database_url:
        pytest.skip("TEST_DATABASE_URL is required")
    url = make_url(settings.test_database_url)
    if url.drivername != "postgresql+psycopg" or url.database != "hotelhub_test":
        pytest.fail("Catalog tests require the dedicated hotelhub_test database")
    engine = create_engine(settings.test_database_url, connect_args={"connect_timeout": 5})
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    now = datetime.now(timezone.utc)
    prefix = uuid4().hex[:8]
    categories = [RoomCategory(id=uuid4(), name=f"{prefix}-{n}", description="Test", base_nightly_rate=Decimal(price)) for n, price in enumerate(("7000.00", "9000.00"))]
    amenities = [Amenity(id=uuid4(), name=f"{prefix}-amenity-{n}") for n in range(2)]
    user = User(id=uuid4(), name="Test", email=f"{prefix}@example.com", password_hash="test-hash", role="Customer", created_at=now)
    session.add_all([*categories, *amenities, user])
    session.flush()
    rooms = [Room(id=uuid4(), category_id=categories[1 if i == 3 else 0].id, number=f"{prefix}-{i}", capacity=3 if i == 2 else 2, description="Test room", photo_references=["/test.jpg"], is_active=i != 5, created_at=now) for i in range(6)]
    services = [AdditionalService(id=uuid4(), type="spa", description=f"{prefix}-{i}", unit_price=Decimal("123.40"), is_active=i == 0) for i in range(2)]
    session.add_all([*rooms, *services])
    session.flush()
    session.add_all([RoomAmenity(room_id=room.id, amenity_id=amenities[0].id) for room in rooms])
    session.add_all([RoomAmenity(room_id=rooms[i].id, amenity_id=amenities[1].id) for i in (0, 3)])
    for i, status in enumerate(("Pending", "Confirmed", "CheckedIn", "Completed", "Cancelled")):
        session.add(Booking(id=uuid4(), customer_id=user.id, room_id=rooms[i].id, category_id=rooms[i].category_id,
                            check_in=date(2034, 1, 10), check_out=date(2034, 1, 12), status=status,
                            pricing_strategy="standard", pricing_parameters={}, base_rate_snapshot=Decimal("100.00"),
                            room_subtotal=Decimal("200.00"), total=Decimal("200.00"), created_at=now, updated_at=now,
                            confirmed_at=now if status in ("Confirmed", "CheckedIn", "Completed") else None,
                            checked_in_at=now if status in ("CheckedIn", "Completed") else None,
                            completed_at=now if status == "Completed" else None,
                            cancelled_at=now if status == "Cancelled" else None))
    session.flush()
    test_app = FastAPI()
    test_app.include_router(app.router)
    test_app.exception_handlers.update(app.exception_handlers)
    test_app.dependency_overrides[get_session] = lambda: session
    with TestClient(test_app) as client:
        yield client, rooms, categories, amenities, services
    session.close()
    transaction.rollback()
    connection.close()
    engine.dispose()


def list_ids(response):
    assert response.status_code == 200
    return {item["id"] for item in response.json()["items"]}


def test_public_room_details_and_inactive(catalog):
    client, rooms, _, amenities, _ = catalog
    response = client.get(f"/api/v1/rooms/{rooms[0].id}")
    assert response.status_code == 200
    data = response.json()
    assert data["number"] == rooms[0].number and data["category"]["base_nightly_rate"] == "7000.00"
    assert {item["id"] for item in data["amenities"]} == {str(a.id) for a in amenities}
    assert data["photo_references"] == ["/test.jpg"] and data["is_active"] is True
    assert client.get(f"/api/v1/rooms/{rooms[5].id}").status_code == 404
    assert client.get(f"/api/v1/rooms/{uuid4()}").status_code == 404
    assert client.get("/api/v1/rooms/not-a-uuid").status_code == 422


def test_public_lists_and_service_prices(catalog):
    client, _, categories, amenities, services = catalog
    assert {str(c.id) for c in categories} <= list_ids(client.get("/api/v1/room-categories?page_size=100"))
    assert {str(a.id) for a in amenities} <= list_ids(client.get("/api/v1/amenities?page_size=100"))
    response = client.get("/api/v1/services?page_size=100")
    ids = list_ids(response)
    assert str(services[0].id) in ids and str(services[1].id) not in ids
    item = next(item for item in response.json()["items"] if item["id"] == str(services[0].id))
    assert item["unit_price"] == "123.40"


def test_filters_pagination_and_all_amenities(catalog):
    client, rooms, _, amenities, _ = catalog
    common = str(amenities[0].id)
    extra = str(amenities[1].id)
    response = client.get("/api/v1/rooms", params=[("amenity_id", common), ("amenity_id", extra), ("min_price", "8000"), ("max_price", "9000"), ("capacity", "2")])
    assert list_ids(response) == {str(rooms[3].id)} and response.json()["total"] == 1
    response = client.get("/api/v1/rooms", params={"amenity_id": common, "capacity": 3})
    assert list_ids(response) == {str(rooms[2].id)}
    response = client.get("/api/v1/rooms", params={"amenity_id": common, "max_price": "7000.00", "page_size": 2, "page": 2})
    assert response.json()["total"] == 4 and response.json()["page"] == 2
    assert [item["id"] for item in response.json()["items"]] == [str(rooms[2].id), str(rooms[4].id)]
    response = client.get("/api/v1/rooms", params=[("amenity_id", common), ("amenity_id", common)])
    assert response.json()["total"] == 5
    response = client.get("/api/v1/rooms", params={"amenity_id": common, "page": 999999999999999999999})
    assert response.status_code == 200 and response.json()["items"] == [] and response.json()["total"] == 5


def test_half_open_availability_and_statuses(catalog):
    client, rooms, _, amenities, _ = catalog
    params = {"amenity_id": str(amenities[0].id), "check_in": "2034-01-10", "check_out": "2034-01-12"}
    assert list_ids(client.get("/api/v1/rooms", params=params)) == {str(rooms[3].id), str(rooms[4].id)}
    params.update(check_in="2034-01-12", check_out="2034-01-13")
    assert list_ids(client.get("/api/v1/rooms", params=params)) == {str(room.id) for room in rooms[:5]}
    params.update(check_in="2034-01-09", check_out="2034-01-10")
    assert list_ids(client.get("/api/v1/rooms", params=params)) == {str(room.id) for room in rooms[:5]}


def test_room_list_loads_amenities_in_bulk(catalog):
    client, _, _, amenities, _ = catalog
    engine = client.app.dependency_overrides[get_session]().get_bind()
    statements = []

    def count_queries(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", count_queries)
    try:
        response = client.get("/api/v1/rooms", params={"amenity_id": str(amenities[0].id)})
        assert response.status_code == 200 and response.json()["total"] == 5
        assert len(statements) == 3
    finally:
        event.remove(engine, "before_cursor_execute", count_queries)


@pytest.mark.parametrize("params,code", [
    ({"min_price": "-1"}, 422), ({"max_price": "NaN"}, 422), ({"min_price": "10", "max_price": "9"}, 422),
    ({"capacity": "0"}, 422), ({"capacity": "bad"}, 422), ({"amenity_id": "bad"}, 422),
    ({"check_in": "2034-01-01"}, 422), ({"check_out": "2034-01-02"}, 422),
    ({"check_in": "2034-01-02", "check_out": "2034-01-02"}, 422),
    ({"check_in": "2034-01-03", "check_out": "2034-01-02"}, 422),
    ({"page": 0}, 422), ({"page_size": 101}, 422), ({"unknown": "1"}, 400),
])
def test_invalid_filters(catalog, params, code):
    response = catalog[0].get("/api/v1/rooms", params=params)
    assert response.status_code == code
    assert "error" in response.json()


def test_unknown_query_parameters_on_lists_and_detail(catalog):
    client, rooms, _, _, _ = catalog
    for path in ("/api/v1/room-categories", "/api/v1/amenities", "/api/v1/services", f"/api/v1/rooms/{rooms[0].id}"):
        assert client.get(path, params={"unknown": "1"}).status_code == 400
