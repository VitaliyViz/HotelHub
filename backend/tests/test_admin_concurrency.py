from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from threading import Barrier
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select

from app.infrastructure.models import AdditionalService, Booking, BookingServiceItem, Room, RoomActivityPeriod
from test_booking_api import authorization, booking_env


def test_extension_against_room_deactivation(booking_env):
    client, factory, ids, body = booking_env
    customer, admin = authorization(ids["user"]), authorization(ids["admin"])
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    with factory.begin() as session:
        session.add(RoomActivityPeriod(id=uuid4(), room_id=ids["room"], start_date=today, end_date=None))
    try:
        response = client.post("/api/v1/bookings", headers=customer, json=body)
        assert response.status_code == 201
        booking_id = response.json()["id"]
        end = date.fromisoformat(body["check_out"]) + timedelta(days=1)
        barrier = Barrier(2, timeout=5)
        def extend():
            barrier.wait()
            return client.post(f"/api/v1/bookings/{booking_id}/extend", headers=customer, json={"check_out": end.isoformat()}).status_code
        def deactivate():
            barrier.wait()
            return client.patch(f"/api/v1/admin/rooms/{ids['room']}", headers=admin, json={"is_active": False}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(extend), pool.submit(deactivate)
            assert (first.result(timeout=15), second.result(timeout=15)) == (200, 409)
        with factory() as session:
            assert session.get(Room, ids["room"]).is_active
            assert session.get(Booking, booking_id).check_out == end
            periods = session.scalars(select(RoomActivityPeriod).where(RoomActivityPeriod.room_id == ids["room"])).all()
            assert len(periods) == 1 and periods[0].end_date is None
    finally:
        with factory.begin() as session:
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == ids["room"]))


def test_booking_service_selection_against_deactivation(booking_env):
    client, factory, ids, body = booking_env
    customer, admin = authorization(ids["user"]), authorization(ids["admin"])
    barrier = Barrier(2, timeout=5)
    def create():
        barrier.wait()
        return client.post("/api/v1/bookings", headers=customer, json=body)
    def deactivate():
        barrier.wait()
        return client.patch(f"/api/v1/admin/services/{ids['meal']}", headers=admin, json={"is_active": False})
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.submit(create), pool.submit(deactivate)
        booking, service = first.result(timeout=15), second.result(timeout=15)
    assert service.status_code == 200
    assert booking.status_code in (201, 422)
    with factory() as session:
        assert not session.get(AdditionalService, ids["meal"]).is_active
        records = session.scalars(select(Booking).where(Booking.customer_id == ids["user"])).all()
        if booking.status_code == 201:
            assert len(records) == 1
            item = session.scalar(select(BookingServiceItem).where(BookingServiceItem.booking_id == records[0].id, BookingServiceItem.service_id == ids["meal"]))
            assert item is not None and str(item.unit_price_snapshot) == "10.25"
        else:
            assert not records
