from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, func, select, update
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.api.booking import get_publisher
from app.api.dependencies import get_session
from app.config import settings
from app.domain.events import BookingEventPublisher, BookingEventSubscriber
from app.infrastructure.booking_repository import BookingRepository, NotificationSubscriber
from app.infrastructure.models import (AdditionalService, Booking, BookingNightlyRate, BookingServiceItem, LoyaltyTransaction,
                                       Notification, Room, RoomCategory, User)
from app.infrastructure.security import create_access_token
from app.main import app


@pytest.fixture
def booking_env():
    if not settings.test_database_url:
        pytest.skip("TEST_DATABASE_URL is required")
    url = make_url(settings.test_database_url)
    if url.drivername != "postgresql+psycopg" or url.database != "hotelhub_test":
        pytest.fail("Booking tests require the dedicated hotelhub_test database")
    engine = create_engine(settings.test_database_url, isolation_level="READ COMMITTED", connect_args={"connect_timeout": 5, "options": "-c statement_timeout=5000 -c lock_timeout=5000"}, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    now = datetime.now(timezone.utc)
    tag = uuid4().hex[:12]
    ids = {key: uuid4() for key in ("user", "admin", "category", "room", "inactive_room", "meal", "spa", "inactive_service")}
    with factory.begin() as session:
        session.add_all([User(id=ids[role], name="Test", email=f"{tag}-{role}@example.com", password_hash="test-hash", role=value, created_at=now) for role, value in (("user", "Customer"), ("admin", "Administrator"))])
        session.add(RoomCategory(id=ids["category"], name=tag, description="Test", base_nightly_rate=Decimal("100.05")))
        session.flush()
        session.add_all([Room(id=ids[key], category_id=ids["category"], number=f"{tag}-{key}", capacity=2, description="Test", photo_references=[], is_active=active, created_at=now) for key, active in (("room", True), ("inactive_room", False))])
        session.add_all([AdditionalService(id=ids[key], type=kind, description=kind, unit_price=Decimal(price), is_active=active) for key, kind, price, active in (("meal", "meals", "10.25", True), ("spa", "spa", "15.50", True), ("inactive_service", "transfer", "10.00", False))])
    test_app = FastAPI()
    test_app.include_router(app.router)
    test_app.exception_handlers.update(app.exception_handlers)

    def test_session():
        with factory() as session:
            yield session

    test_app.dependency_overrides[get_session] = test_session
    start = date(datetime.now(timezone.utc).year + 2, 1, 10)
    body = {"room_id": str(ids["room"]), "check_in": start.isoformat(), "check_out": (start + timedelta(days=2)).isoformat(), "services": [{"service_id": str(ids["meal"]), "quantity": 2}, {"service_id": str(ids["spa"]), "quantity": 1}]}
    with TestClient(test_app) as client:
        yield client, factory, ids, body
    with factory.begin() as session:
        booking_ids = select(Booking.id).where(Booking.customer_id == ids["user"])
        session.execute(delete(Notification).where(Notification.recipient_id == ids["user"]))
        session.execute(delete(LoyaltyTransaction).where(LoyaltyTransaction.customer_id == ids["user"]))
        session.execute(delete(BookingServiceItem).where(BookingServiceItem.booking_id.in_(booking_ids)))
        session.execute(delete(BookingNightlyRate).where(BookingNightlyRate.booking_id.in_(booking_ids)))
        session.execute(delete(Booking).where(Booking.customer_id == ids["user"]))
        session.execute(delete(Room).where(Room.id.in_((ids["room"], ids["inactive_room"]))))
        session.execute(delete(RoomCategory).where(RoomCategory.id == ids["category"]))
        session.execute(delete(AdditionalService).where(AdditionalService.id.in_((ids["meal"], ids["spa"], ids["inactive_service"]))))
        session.execute(delete(User).where(User.id.in_((ids["user"], ids["admin"]))))
    engine.dispose()


def authorization(user_id):
    return {"Authorization": "Bearer " + create_access_token(user_id)}


def counts(factory, user_id):
    with factory() as session:
        bookings = select(Booking.id).where(Booking.customer_id == user_id)
        return (session.scalar(select(func.count()).select_from(Booking).where(Booking.customer_id == user_id)),
                session.scalar(select(func.count()).select_from(BookingNightlyRate).where(BookingNightlyRate.booking_id.in_(bookings))),
                session.scalar(select(func.count()).select_from(BookingServiceItem).where(BookingServiceItem.booking_id.in_(bookings))),
                session.scalar(select(func.count()).select_from(Notification).where(Notification.recipient_id == user_id)))


def test_preview_create_and_snapshots(booking_env):
    client, factory, ids, body = booking_env
    headers = authorization(ids["user"])
    before = counts(factory, ids["user"])
    quote = client.post("/api/v1/bookings/preview", json=body, headers=headers)
    assert quote.status_code == 200 and quote.json()["total"] == "236.10"
    assert quote.json()["currency"] == "UAH" and len(quote.json()["services"]) == 2
    assert counts(factory, ids["user"]) == before
    with factory.begin() as session:
        session.execute(update(RoomCategory).where(RoomCategory.id == ids["category"]).values(base_nightly_rate=Decimal("120.00")))
        session.execute(update(AdditionalService).where(AdditionalService.id == ids["meal"]).values(unit_price=Decimal("20.00")))
    created = client.post("/api/v1/bookings", json=body, headers=headers)
    assert created.status_code == 201
    data = created.json()
    assert data["status"] == "Pending" and data["customer_id"] == str(ids["user"])
    assert data["total"] == "295.50" and data["room_subtotal"] == "240.00"
    assert counts(factory, ids["user"]) == (1, 2, 2, 1)
    with factory.begin() as session:
        stored = session.get(Booking, data["id"])
        assert stored.pricing_strategy == "standard" and stored.pricing_parameters == {} and stored.base_rate_snapshot == Decimal("120.00")
        assert [night.rate for night in session.scalars(select(BookingNightlyRate).where(BookingNightlyRate.booking_id == stored.id).order_by(BookingNightlyRate.night_date))] == [Decimal("120.00"), Decimal("120.00")]
        assert sorted(item.line_total for item in session.scalars(select(BookingServiceItem).where(BookingServiceItem.booking_id == stored.id))) == [Decimal("15.50"), Decimal("40.00")]
        session.execute(update(RoomCategory).where(RoomCategory.id == ids["category"]).values(base_nightly_rate=Decimal("900.00")))
        session.execute(update(AdditionalService).where(AdditionalService.id == ids["meal"]).values(unit_price=Decimal("70.00")))
    with factory() as session:
        stored = session.get(Booking, data["id"])
        assert stored.base_rate_snapshot == Decimal("120.00") and stored.total == Decimal("295.50")
        assert sorted(item.unit_price_snapshot for item in session.scalars(select(BookingServiceItem).where(BookingServiceItem.booking_id == stored.id))) == [Decimal("15.50"), Decimal("20.00")]


def test_authorization_and_validation(booking_env):
    client, _, ids, body = booking_env
    path = "/api/v1/bookings"
    for endpoint in (path, path + "/preview"):
        assert client.post(endpoint, json=body).status_code == 401
        assert client.post(endpoint, json=body, headers={"Authorization": "Bearer broken"}).status_code == 401
        assert client.post(endpoint, json=body, headers=authorization(ids["admin"])).status_code == 403
    headers = authorization(ids["user"])
    cases = [({**body, "customer_id": str(ids["admin"])}, 422), ({**body, "total": "1.00"}, 422),
             ({**body, "pricing_strategy": "standard"}, 422), ({**body, "status": "Confirmed"}, 422),
             ({**body, "room_id": str(uuid4())}, 404), ({**body, "room_id": str(ids["inactive_room"])}, 409),
             ({**body, "check_in": "2000-01-01"}, 422), ({**body, "check_out": body["check_in"]}, 422),
             ({**body, "services": [{"service_id": str(uuid4()), "quantity": 1}]}, 404),
             ({**body, "services": [{"service_id": str(ids["inactive_service"]), "quantity": 1}]}, 422),
             ({**body, "services": [{"service_id": str(ids["meal"]), "quantity": 0}]}, 422),
             ({**body, "services": [{"service_id": str(ids["meal"]), "quantity": True}]}, 422),
             ({**body, "services": [{"service_id": str(ids["meal"]), "quantity": 1, "unit_price": "0.01"}]}, 422),
             ({**body, "services": [body["services"][0], body["services"][0]]}, 422)]
    for invalid, code in cases:
        response = client.post(path, json=invalid, headers=headers)
        assert response.status_code == code and "error" in response.json()


@pytest.mark.parametrize("terminal", ["Cancelled", "Completed"])
def test_overlap_adjacent_and_terminal_statuses(booking_env, terminal):
    client, factory, ids, body = booking_env
    headers = authorization(ids["user"])
    first = client.post("/api/v1/bookings", json=body, headers=headers)
    assert first.status_code == 201
    assert client.post("/api/v1/bookings", json=body, headers=headers).status_code == 409
    adjacent = {**body, "check_in": body["check_out"], "check_out": (date.fromisoformat(body["check_out"]) + timedelta(days=1)).isoformat()}
    assert client.post("/api/v1/bookings", json=adjacent, headers=headers).status_code == 201
    now = datetime.now(timezone.utc)
    changes = {"status": terminal, "cancelled_at": now} if terminal == "Cancelled" else {"status": terminal, "confirmed_at": now, "checked_in_at": now, "completed_at": now}
    with factory.begin() as session:
        session.execute(update(Booking).where(Booking.id == first.json()["id"]).values(**changes))
    assert client.post("/api/v1/bookings", json=body, headers=headers).status_code == 201


def test_database_overlap_conflict_translates_to_409(booking_env, monkeypatch):
    client, factory, ids, body = booking_env
    headers = authorization(ids["user"])
    assert client.post("/api/v1/bookings", json=body, headers=headers).status_code == 201
    monkeypatch.setattr(BookingRepository, "available", lambda *args: True)
    response = client.post("/api/v1/bookings", json=body, headers=headers)
    assert response.status_code == 409 and response.json()["error"]["code"] == "room_unavailable"
    assert counts(factory, ids["user"]) == (1, 2, 2, 1)


def test_concurrent_creation_only_one_wins(booking_env):
    client, factory, ids, body = booking_env
    headers = authorization(ids["user"])
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(client.post, "/api/v1/bookings", json=body, headers=headers) for _ in range(2)]
        assert sorted(future.result(timeout=15).status_code for future in futures) == [201, 409]
    assert counts(factory, ids["user"]) == (1, 2, 2, 1)


def test_subscriber_failure_rolls_back(booking_env):
    client, factory, ids, body = booking_env

    class FailingSubscriber(BookingEventSubscriber):
        def handle(self, event):
            raise RuntimeError("Subscriber failure")

    def failing_publisher(session=Depends(get_session)):
        publisher = BookingEventPublisher()
        publisher.subscribe(NotificationSubscriber(session))
        publisher.subscribe(FailingSubscriber())
        return publisher

    client.app.dependency_overrides[get_publisher] = failing_publisher
    with pytest.raises(RuntimeError):
        client.post("/api/v1/bookings", json=body, headers=authorization(ids["user"]))
    assert counts(factory, ids["user"]) == (0, 0, 0, 0)
