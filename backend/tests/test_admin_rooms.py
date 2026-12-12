from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import delete, event, select

from app.infrastructure.models import Amenity, Room, RoomActivityPeriod, RoomAmenity, RoomCategory
from test_booking_api import authorization, booking_env


@pytest.mark.parametrize("state", ["Pending", "Confirmed", "CheckedIn"])
def test_each_active_booking_blocks_deactivation(booking_env, state):
    client, factory, ids, body = booking_env
    admin, customer = authorization(ids["admin"]), authorization(ids["user"])
    from datetime import timedelta
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    body = {**body, "check_in": today.isoformat(), "check_out": (today + timedelta(days=1)).isoformat()}
    with factory.begin() as session:
        session.add(RoomActivityPeriod(id=uuid4(), room_id=ids["room"], start_date=today, end_date=None))
    try:
        booking = client.post("/api/v1/bookings", headers=customer, json=body).json()
        base = f"/api/v1/admin/bookings/{booking['id']}"
        if state in ("Confirmed", "CheckedIn"):
            assert client.post(base + "/confirm", headers=admin).status_code == 200
        if state == "CheckedIn":
            assert client.post(base + "/check-in", headers=admin).status_code == 200
        assert client.patch(f"/api/v1/admin/rooms/{ids['room']}", headers=admin, json={"is_active": False}).status_code == 409
    finally:
        with factory.begin() as session:
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == ids["room"]))


def test_room_crud_activity_and_validation(booking_env):
    client, factory, ids, _ = booking_env
    admin, customer = authorization(ids["admin"]), authorization(ids["user"])
    amenity = uuid4()
    number = uuid4().hex[:20]
    with factory.begin() as session:
        session.add(Amenity(id=amenity, name=uuid4().hex))
    payload = {"number": number, "category_id": str(ids["category"]), "capacity": 2, "description": "Room", "photo_references": ["/room.jpg"], "amenity_ids": [str(amenity)], "is_active": False}
    room_id = None
    try:
        path = "/api/v1/admin/rooms"
        assert client.get(path).status_code == 401
        assert client.post(path, headers=customer, json=payload).status_code == 403
        for invalid in ({"capacity": 0}, {"number": " "}, {"amenity_ids": [str(amenity), str(amenity)]}, {"photo_references": [""]}, {"unknown": 1}):
            assert client.post(path, headers=admin, json={**payload, **invalid}).status_code == 422
        for invalid in ({"category_id": str(uuid4())}, {"amenity_ids": [str(uuid4())]}):
            assert client.post(path, headers=admin, json={**payload, **invalid}).status_code == 404
        created = client.post(path, headers=admin, json=payload)
        assert created.status_code == 201
        room_id = created.json()["id"]
        url = f"{path}/{room_id}"
        assert client.post(path, headers=admin, json=payload).status_code == 409
        assert client.get(url, headers=admin).json()["amenities"][0]["id"] == str(amenity)
        assert client.get(path, headers=admin, params={"is_active": "false", "page_size": 100}).json()["total"] >= 1
        assert client.get(path, headers=admin, params={"page": 999999, "page_size": 1}).json()["items"] == []
        for invalid in ({}, {"capacity": None}, {"amenity_ids": None}, {"amenity_ids": [str(uuid4())]}):
            assert client.patch(url, headers=admin, json=invalid).status_code in (404, 422)
        assert client.patch(url, headers=admin, json={"amenity_ids": [], "is_active": True}).status_code == 200
        with factory() as session:
            period = session.scalar(select(RoomActivityPeriod).where(RoomActivityPeriod.room_id == room_id))
            assert period.start_date == datetime.now(ZoneInfo("Europe/Kyiv")).date() and period.end_date is None
        assert client.patch(url, headers=admin, json={"is_active": False}).status_code == 200
        assert client.patch(url, headers=admin, json={"is_active": False}).status_code == 200
        assert client.delete(url, headers=admin).status_code == 204
        room_id = None
    finally:
        with factory.begin() as session:
            if room_id:
                session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == room_id))
                session.execute(delete(RoomAmenity).where(RoomAmenity.room_id == room_id))
                session.execute(delete(Room).where(Room.id == room_id))
            session.execute(delete(Amenity).where(Amenity.id == amenity))


def test_booking_guards_and_category_snapshot(booking_env):
    client, factory, ids, body = booking_env
    admin, customer = authorization(ids["admin"]), authorization(ids["user"])
    new_id = uuid4()
    with factory.begin() as session:
        session.add(RoomCategory(id=new_id, name=uuid4().hex, description="New", base_nightly_rate=100))
        session.add(RoomActivityPeriod(id=uuid4(), room_id=ids["room"], start_date=datetime.now(ZoneInfo("Europe/Kyiv")).date(), end_date=None))
    try:
        booking = client.post("/api/v1/bookings", headers=customer, json=body).json()
        url = f"/api/v1/admin/rooms/{ids['room']}"
        assert client.patch(url, headers=admin, json={"is_active": False}).status_code == 409
        assert client.delete(url, headers=admin).status_code == 409
        assert client.patch(url, headers=admin, json={"category_id": str(new_id)}).status_code == 200
        stored = client.get(f"/api/v1/admin/bookings/{booking['id']}", headers=admin).json()
        assert stored["category_id"] == str(ids["category"]) and stored["nightly_rates"] == booking["nightly_rates"]
    finally:
        with factory.begin() as session:
            room = session.get(Room, ids["room"])
            room.category_id = ids["category"]
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == ids["room"]))
            session.flush()
            session.execute(delete(RoomCategory).where(RoomCategory.id == new_id))


def test_creation_races_deactivation(booking_env):
    client, factory, ids, body = booking_env
    admin, customer = authorization(ids["admin"]), authorization(ids["user"])
    with factory.begin() as session:
        session.add(RoomActivityPeriod(id=uuid4(), room_id=ids["room"], start_date=datetime.now(ZoneInfo("Europe/Kyiv")).date(), end_date=None))
    barrier = Barrier(2)
    def create():
        barrier.wait()
        return client.post("/api/v1/bookings", headers=customer, json=body).status_code
    def deactivate():
        barrier.wait()
        return client.patch(f"/api/v1/admin/rooms/{ids['room']}", headers=admin, json={"is_active": False}).status_code
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            a, b = executor.submit(create), executor.submit(deactivate)
            assert (a.result(timeout=15), b.result(timeout=15)) in ((201, 409), (409, 200))
    finally:
        with factory.begin() as session:
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == ids["room"]))


def test_delete_new_active_room_preserves_historical_occupancy(booking_env):
    client, factory, ids, _ = booking_env
    admin = authorization(ids["admin"])
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    params = {"start": (today - timedelta(days=3)).isoformat(), "end": (today + timedelta(days=1)).isoformat()}
    report_url = "/api/v1/admin/reports/occupancy"
    before = client.get(report_url, headers=admin, params=params)
    assert before.status_code == 200
    payload = {"number": uuid4().hex[:20], "category_id": str(ids["category"]), "capacity": 2,
               "description": "New room", "photo_references": [], "amenity_ids": [], "is_active": True}
    created = client.post("/api/v1/admin/rooms", headers=admin, json=payload)
    assert created.status_code == 201
    room_id = created.json()["id"]
    try:
        with factory() as session:
            period = session.scalar(select(RoomActivityPeriod).where(RoomActivityPeriod.room_id == room_id))
            assert period is not None and period.start_date == today
        response = client.delete(f"/api/v1/admin/rooms/{room_id}", headers=admin)
        assert response.status_code == 204 and response.content == b""
        with factory() as session:
            assert session.get(Room, room_id) is None
            assert session.scalar(select(RoomActivityPeriod).where(RoomActivityPeriod.room_id == room_id)) is None
        assert client.get(report_url, headers=admin, params=params).json() == before.json()
    finally:
        with factory.begin() as session:
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == room_id))
            session.execute(delete(RoomAmenity).where(RoomAmenity.room_id == room_id))
            session.execute(delete(Room).where(Room.id == room_id))


def test_historical_activity_blocks_deletion_and_preserves_dependencies(booking_env):
    client, factory, ids, _ = booking_env
    room_id, amenity_id, period_id = ids["inactive_room"], uuid4(), uuid4()
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    with factory.begin() as session:
        session.add(Amenity(id=amenity_id, name=uuid4().hex))
        session.add(RoomActivityPeriod(id=period_id, room_id=room_id, start_date=today - timedelta(days=2), end_date=today))
        session.flush()
        session.add(RoomAmenity(room_id=room_id, amenity_id=amenity_id))
    try:
        response = client.delete(f"/api/v1/admin/rooms/{room_id}", headers=authorization(ids["admin"]))
        assert response.status_code == 409 and "historical activity" in response.json()["error"]["message"]
        with factory() as session:
            assert session.get(Room, room_id) is not None
            assert session.get(RoomActivityPeriod, period_id) is not None
            assert session.get(RoomAmenity, (room_id, amenity_id)) is not None
    finally:
        with factory.begin() as session:
            session.execute(delete(RoomAmenity).where(RoomAmenity.room_id == room_id))
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == room_id))
            session.execute(delete(Amenity).where(Amenity.id == amenity_id))


@pytest.mark.parametrize("terminal", [False, True])
def test_booking_reference_blocks_room_deletion(booking_env, terminal):
    client, factory, ids, body = booking_env
    result = client.post("/api/v1/bookings", headers=authorization(ids["user"]), json=body)
    assert result.status_code == 201
    if terminal:
        assert client.post(f"/api/v1/bookings/{result.json()['id']}/cancel", headers=authorization(ids["user"])).status_code == 200
    response = client.delete(f"/api/v1/admin/rooms/{ids['room']}", headers=authorization(ids["admin"]))
    assert response.status_code == 409 and "booking" in response.json()["error"]["message"]
    with factory() as session:
        assert session.get(Room, ids["room"]) is not None


def test_delete_failure_rolls_back_dependent_cleanup(booking_env):
    client, factory, ids, _ = booking_env
    room_id, amenity_id, period_id = ids["room"], uuid4(), uuid4()
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    with factory.begin() as session:
        session.add(Amenity(id=amenity_id, name=uuid4().hex))
        session.add(RoomActivityPeriod(id=period_id, room_id=room_id, start_date=today, end_date=None))
        session.flush()
        session.add(RoomAmenity(room_id=room_id, amenity_id=amenity_id))
    engine = factory.kw["bind"]
    def fail_delete(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("DELETE FROM rooms "):
            raise RuntimeError("Injected failure after dependent cleanup")
    event.listen(engine, "before_cursor_execute", fail_delete)
    try:
        with pytest.raises(RuntimeError, match="Injected failure"):
            client.delete(f"/api/v1/admin/rooms/{room_id}", headers=authorization(ids["admin"]))
        with factory() as session:
            assert session.get(Room, room_id) is not None
            assert session.get(RoomActivityPeriod, period_id) is not None
            assert session.get(RoomAmenity, (room_id, amenity_id)) is not None
    finally:
        event.remove(engine, "before_cursor_execute", fail_delete)
        with factory.begin() as session:
            session.execute(delete(RoomAmenity).where(RoomAmenity.room_id == room_id))
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == room_id))
            session.execute(delete(Amenity).where(Amenity.id == amenity_id))
