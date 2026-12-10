from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi import Depends
from sqlalchemy import select, update

from app.api.booking import get_publisher
from app.api.dependencies import get_session
from app.domain.events import BookingEventPublisher, BookingEventSubscriber
from app.infrastructure.booking_repository import LoyaltySubscriber, NotificationSubscriber
from app.infrastructure.models import Booking, BookingNightlyRate, LoyaltyTransaction, Notification, RoomCategory, User
from test_booking_api import authorization, booking_env  # shared isolated PostgreSQL fixture


def test_lifecycle_loyalty_and_customer_account(booking_env):
    client, _, ids, body = booking_env
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    body = {**body, "check_in": today.isoformat(), "check_out": (today + timedelta(days=2)).isoformat()}
    customer = authorization(ids["user"])
    admin = authorization(ids["admin"])
    created = client.post("/api/v1/bookings", json=body, headers=customer)
    assert created.status_code == 201
    booking_id = created.json()["id"]
    assert client.get("/api/v1/profile", headers=customer).status_code == 200
    assert client.patch("/api/v1/profile", json={"name": "Updated"}, headers=customer).json()["name"] == "Updated"
    assert client.get("/api/v1/bookings", headers=customer).json()["total"] == 1
    assert client.get(f"/api/v1/bookings/{booking_id}", headers=customer).status_code == 200
    assert client.post(f"/api/v1/admin/bookings/{booking_id}/confirm", headers=customer).status_code == 403
    assert client.post(f"/api/v1/admin/bookings/{booking_id}/confirm", headers=admin).json()["status"] == "Confirmed"
    assert client.post(f"/api/v1/admin/bookings/{booking_id}/check-in", headers=admin).json()["status"] == "CheckedIn"
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(client.post, f"/api/v1/admin/bookings/{booking_id}/check-out", headers=admin) for _ in range(2)]
        assert sorted(f.result(timeout=15).status_code for f in futures) == [200, 409]
    assert client.get("/api/v1/loyalty", headers=customer).json()["balance"] == 11
    assert client.get("/api/v1/loyalty/transactions", headers=customer).json()["total"] == 1
    notices = client.get("/api/v1/notifications?unread=true", headers=customer).json()
    assert notices["total"] >= 5
    notice_id = notices["items"][0]["id"]
    first = client.patch(f"/api/v1/notifications/{notice_id}/read", headers=customer).json()
    second = client.patch(f"/api/v1/notifications/{notice_id}/read", headers=customer).json()
    assert first["read_at"] == second["read_at"]


def test_extension_and_cancellation(booking_env):
    client, _, ids, body = booking_env
    headers = authorization(ids["user"])
    created = client.post("/api/v1/bookings", json=body, headers=headers).json()
    booking_id = created["id"]
    new_date = (datetime.fromisoformat(body["check_out"]).date() + timedelta(days=1)).isoformat()
    extended = client.post(f"/api/v1/bookings/{booking_id}/extend", json={"check_out": new_date}, headers=headers)
    assert extended.status_code == 200
    data = extended.json()
    assert data["pricing_strategy"] == created["pricing_strategy"]
    assert data["nightly_rates"][:2] == created["nightly_rates"] and data["services"] == created["services"]
    assert client.post(f"/api/v1/bookings/{booking_id}/cancel", headers=headers).json()["status"] == "Cancelled"
    assert client.post(f"/api/v1/bookings/{booking_id}/extend", json={"check_out": new_date}, headers=headers).status_code == 409


def test_ownership_profile_validation_and_duplicate_email(booking_env):
    client, factory, ids, body = booking_env
    owner = authorization(ids["user"])
    with factory.begin() as session:
        other = session.get(User, ids["admin"])
        other.role = "Customer"
        other_email = other.email
    other_headers = authorization(ids["admin"])
    booking = client.post("/api/v1/bookings", json=body, headers=owner).json()
    notice = client.get("/api/v1/notifications", headers=owner).json()["items"][0]
    for path, method in ((f"/api/v1/bookings/{booking['id']}", "get"), (f"/api/v1/bookings/{booking['id']}/cancel", "post"), (f"/api/v1/notifications/{notice['id']}/read", "patch")):
        assert getattr(client, method)(path, headers=other_headers).status_code == 403
    assert client.patch("/api/v1/profile", headers=owner, json={"email": other_email.upper()}).status_code == 409
    for payload in ({}, {"name": " "}, {"email": "invalid"}, {"role": "Administrator"}, {"name": None}):
        assert client.patch("/api/v1/profile", headers=owner, json=payload).status_code == 422


def test_completion_subscriber_failure_rolls_back_all_writes(booking_env):
    client, factory, ids, body = booking_env
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    body = {**body, "check_in": today.isoformat(), "check_out": (today + timedelta(days=2)).isoformat()}
    customer, admin = authorization(ids["user"]), authorization(ids["admin"])
    booking_id = client.post("/api/v1/bookings", json=body, headers=customer).json()["id"]
    assert client.post(f"/api/v1/admin/bookings/{booking_id}/confirm", headers=admin).status_code == 200
    assert client.post(f"/api/v1/admin/bookings/{booking_id}/check-in", headers=admin).status_code == 200
    before = client.get("/api/v1/notifications", headers=customer).json()["total"]

    class FailAfterWrites(BookingEventSubscriber):
        def handle(self, event):
            if event.type == "booking_completed":
                raise RuntimeError("test subscriber failure")

    def failing_publisher(session=Depends(get_session)):
        publisher = BookingEventPublisher()
        publisher.subscribe(NotificationSubscriber(session))
        publisher.subscribe(LoyaltySubscriber(session, publisher))
        publisher.subscribe(FailAfterWrites())
        return publisher

    client.app.dependency_overrides[get_publisher] = failing_publisher
    with pytest.raises(RuntimeError):
        client.post(f"/api/v1/admin/bookings/{booking_id}/check-out", headers=admin)
    with factory() as session:
        booking = session.get(Booking, booking_id)
        assert booking.status == "CheckedIn" and booking.completed_at is None
        assert session.scalar(select(LoyaltyTransaction.id).where(LoyaltyTransaction.booking_id == booking.id)) is None
    assert client.get("/api/v1/notifications", headers=customer).json()["total"] == before


def test_extension_preserves_original_standard_policy(booking_env):
    client, factory, ids, body = booking_env
    headers = authorization(ids["user"])
    original = client.post("/api/v1/bookings", json=body, headers=headers).json()
    with factory.begin() as session:
        session.execute(update(RoomCategory).where(RoomCategory.id == ids["category"]).values(base_nightly_rate=Decimal("999.00")))
    end = (datetime.fromisoformat(body["check_in"]).date() + timedelta(days=8)).isoformat()
    response = client.post(f"/api/v1/bookings/{original['id']}/extend", headers=headers, json={"check_out": end})
    assert response.status_code == 200
    result = response.json()
    assert result["pricing_strategy"] == "standard" and len(result["nightly_rates"]) == 8
    assert all(rate["rate"] == "100.05" for rate in result["nightly_rates"])
    assert result["services"] == original["services"]


def test_concurrent_overlapping_extensions(booking_env):
    client, _, ids, body = booking_env
    headers = authorization(ids["user"])
    first = client.post("/api/v1/bookings", json=body, headers=headers).json()
    second_start = datetime.fromisoformat(body["check_out"]).date() + timedelta(days=2)
    second_body = {**body, "check_in": second_start.isoformat(), "check_out": (second_start + timedelta(days=2)).isoformat()}
    second = client.post("/api/v1/bookings", json=second_body, headers=headers).json()
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(client.post, f"/api/v1/bookings/{first['id']}/extend", headers=headers, json={"check_out": (second_start + timedelta(days=n)).isoformat()}) for n in (0, 1)]
        assert [f.result(timeout=15).status_code for f in futures] == [200, 409]
    assert client.get(f"/api/v1/bookings/{second['id']}", headers=headers).status_code == 200


def test_concurrent_check_in_and_existing_occupancy(booking_env):
    client, factory, ids, body = booking_env
    customer, admin = authorization(ids["user"]), authorization(ids["admin"])
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    body = {**body, "check_in": today.isoformat(), "check_out": (today + timedelta(days=1)).isoformat()}
    booking = client.post("/api/v1/bookings", json=body, headers=customer).json()
    assert client.post(f"/api/v1/admin/bookings/{booking['id']}/confirm", headers=admin).status_code == 200
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(client.post, f"/api/v1/admin/bookings/{booking['id']}/check-in", headers=admin) for _ in range(2)]
        assert sorted(f.result(timeout=15).status_code for f in futures) == [200, 409]
    with factory.begin() as session:
        row = session.get(Booking, booking["id"])
        row.check_in = today - timedelta(days=2)
        row.check_out = today
    next_booking = client.post("/api/v1/bookings", json=body, headers=customer).json()
    assert client.post(f"/api/v1/admin/bookings/{next_booking['id']}/confirm", headers=admin).status_code == 200
    assert client.post(f"/api/v1/admin/bookings/{next_booking['id']}/check-in", headers=admin).status_code == 409


def test_concurrent_check_in_two_adjacent_bookings(booking_env):
    # Overlapping active stays are prohibited, so only one adjacent stay can
    # contain today. The earlier stay ends today and is not eligible for check-in.
    client, factory, ids, body = booking_env
    customer, admin = authorization(ids["user"]), authorization(ids["admin"])
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    current = {**body, "check_in": today.isoformat(), "check_out": (today + timedelta(days=1)).isoformat()}
    future = {**body, "check_in": (today + timedelta(days=1)).isoformat(), "check_out": (today + timedelta(days=2)).isoformat()}
    first = client.post("/api/v1/bookings", json=current, headers=customer)
    second = client.post("/api/v1/bookings", json=future, headers=customer)
    assert first.status_code == second.status_code == 201
    first_id, second_id = first.json()["id"], second.json()["id"]
    assert first_id != second_id
    for booking_id in (first_id, second_id):
        assert client.post(f"/api/v1/admin/bookings/{booking_id}/confirm", headers=admin).status_code == 200
    with factory.begin() as session:
        session.execute(update(Booking).where(Booking.id == first_id).values(check_in=today - timedelta(days=1), check_out=today))
        session.execute(update(Booking).where(Booking.id == second_id).values(check_in=today, check_out=today + timedelta(days=1)))
        session.execute(update(BookingNightlyRate).where(BookingNightlyRate.booking_id == first_id).values(night_date=today - timedelta(days=1)))
        session.execute(update(BookingNightlyRate).where(BookingNightlyRate.booking_id == second_id).values(night_date=today))
    barrier = Barrier(2, timeout=5)

    def check_in(booking_id):
        barrier.wait()
        return client.post(f"/api/v1/admin/bookings/{booking_id}/check-in", headers=admin).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(check_in, booking_id) for booking_id in (first_id, second_id)]
        assert sorted(future.result(timeout=15) for future in futures) == [200, 409]
    with factory() as session:
        rows = session.scalars(select(Booking).where(Booking.id.in_((first_id, second_id)))).all()
        assert len(rows) == 2
        assert sum(row.status == "CheckedIn" for row in rows) == 1
