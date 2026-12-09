"""PostgreSQL integration tests; migrations are allowed only on hotelhub_test."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, insert, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.infrastructure.models import Base, Booking, LoyaltyTransaction, Room, RoomActivityPeriod, RoomCategory, User
from app.infrastructure.seed import seed_database
from app.infrastructure.security import hash_password, verify_password


@pytest.fixture(scope="module")
def engine():
    url = settings.test_database_url
    if not url:
        pytest.skip("Set TEST_DATABASE_URL for dedicated PostgreSQL integration tests")
    parsed = make_url(url)
    if parsed.drivername != "postgresql+psycopg" or parsed.database != "hotelhub_test":
        pytest.fail("TEST_DATABASE_URL must use postgresql+psycopg and the dedicated hotelhub_test database")
    if settings.database_url and make_url(settings.database_url).database == parsed.database:
        pytest.fail("Development and test databases must have different names")
    old_url = settings.database_url
    settings.database_url = url
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        command.downgrade(config, "base")
        check_engine = create_engine(url, connect_args={"connect_timeout": 5})
        try:
            assert not (set(inspect(check_engine).get_table_names()) & set(Base.metadata.tables))
        finally:
            check_engine.dispose()
        command.upgrade(config, "head")
    finally:
        settings.database_url = old_url
    db_engine = create_engine(url, isolation_level="READ COMMITTED", connect_args={"connect_timeout": 5})
    yield db_engine
    db_engine.dispose()


def create_data(connection):
    now = datetime.now(timezone.utc)
    customer, other, category, room = (uuid4() for _ in range(4))
    connection.execute(insert(User), [
        {"id": customer, "name": "Customer", "email": f"{customer}@example.test", "password_hash": "test-hash", "role": "Customer", "created_at": now},
        {"id": other, "name": "Other", "email": f"{other}@example.test", "password_hash": "test-hash", "role": "Customer", "created_at": now},
    ])
    connection.execute(insert(RoomCategory).values(id=category, name=str(category), description="Test", base_nightly_rate=Decimal("100.00")))
    connection.execute(insert(Room).values(id=room, category_id=category, number=str(room)[:30], capacity=2, description="Test", photo_references=[], is_active=True, created_at=now))
    return customer, other, category, room, now


def booking(customer, category, room, now, start, end, **overrides):
    values = {"id": uuid4(), "customer_id": customer, "category_id": category, "room_id": room, "check_in": start, "check_out": end, "status": "Pending", "pricing_strategy": "standard", "pricing_parameters": {}, "base_rate_snapshot": Decimal("100.00"), "room_subtotal": Decimal("100.00"), "total": Decimal("100.00"), "created_at": now, "updated_at": now}
    values.update(overrides)
    return values


def expect_sqlstate(connection, statement, state):
    with pytest.raises(DBAPIError) as error:
        with connection.begin_nested():
            connection.execute(statement)
    assert error.value.orig.sqlstate == state


def test_schema_and_migration_cycle(engine):
    assert set(Base.metadata.tables) == set(inspect(engine).get_table_names()) - {"alembic_version"}


def test_seed_repeatability(engine):
    password = settings.demo_admin_password
    if password is None:
        pytest.skip("Set DEMO_ADMIN_PASSWORD locally to test seed")
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    seed_database(factory, password.get_secret_value())
    with engine.connect() as connection:
        counts_before = {name: connection.scalar(text(f'SELECT count(*) FROM "{name}"')) for name in ("users", "room_categories", "rooms", "amenities", "room_amenities", "room_activity_periods", "additional_services")}
    seed_database(factory, password.get_secret_value())
    with engine.connect() as connection:
        counts_after = {name: connection.scalar(text(f'SELECT count(*) FROM "{name}"')) for name in counts_before}
    assert counts_before == counts_after
    assert counts_after["rooms"] >= 9
    assert counts_after["room_categories"] >= 3
    encoded = hash_password(password.get_secret_value())
    assert verify_password(password.get_secret_value(), encoded)
    assert not verify_password(password.get_secret_value() + "-wrong", encoded)


@pytest.mark.parametrize("status,timestamps,valid", [
    ("Pending", {}, True),
    ("Confirmed", {"confirmed_at": True}, True),
    ("CheckedIn", {"confirmed_at": True, "checked_in_at": True}, True),
    ("Completed", {"confirmed_at": True, "checked_in_at": True, "completed_at": True}, True),
    ("Cancelled", {"cancelled_at": True}, True),
    ("Cancelled", {"confirmed_at": True, "cancelled_at": True}, True),
    ("Pending", {"confirmed_at": True}, False),
    ("Confirmed", {}, False),
    ("CheckedIn", {"confirmed_at": True}, False),
    ("Completed", {"confirmed_at": True, "checked_in_at": True}, False),
    ("Cancelled", {"checked_in_at": True, "cancelled_at": True}, False),
])
def test_status_timestamps(engine, status, timestamps, valid):
    with engine.connect() as connection, connection.begin():
        customer, _, category, room, now = create_data(connection)
        values = booking(customer, category, room, now, date(2032, 1, 1), date(2032, 1, 2), status=status, **{key: now for key in timestamps})
        if valid:
            connection.execute(insert(Booking).values(**values))
        else:
            expect_sqlstate(connection, insert(Booking).values(**values), "23514")
        connection.rollback()


def test_constraints_and_loyalty(engine):
    with engine.connect() as connection, connection.begin():
        customer, other, category, room, now = create_data(connection)
        first = booking(customer, category, room, now, date(2030, 1, 1), date(2030, 1, 3))
        connection.execute(insert(Booking).values(**first))
        connection.execute(insert(Booking).values(**booking(customer, category, room, now, date(2030, 1, 3), date(2030, 1, 5))))
        expect_sqlstate(connection, insert(Booking).values(**booking(customer, category, room, now, date(2030, 1, 2), date(2030, 1, 4))), "23P01")
        expect_sqlstate(connection, insert(Booking).values(**booking(customer, category, room, now, date(2030, 2, 1), date(2030, 2, 1))), "23514")
        expect_sqlstate(connection, insert(Booking).values(**booking(customer, category, room, now, date(2030, 2, 1), date(2030, 2, 2), status="Completed")), "23514")
        expect_sqlstate(connection, insert(Booking).values(**booking(customer, category, uuid4(), now, date(2030, 2, 1), date(2030, 2, 2))), "23503")
        email = connection.scalar(select(User.email).where(User.id == customer))
        expect_sqlstate(connection, insert(User).values(id=uuid4(), name="Duplicate", email=email.upper(), password_hash="test-hash", role="Customer", created_at=now), "23505")
        expect_sqlstate(connection, insert(LoyaltyTransaction).values(id=uuid4(), booking_id=first["id"], customer_id=other, points=1, created_at=now), "23503")
        connection.execute(insert(LoyaltyTransaction).values(id=uuid4(), booking_id=first["id"], customer_id=customer, points=1, created_at=now))
        expect_sqlstate(connection, insert(LoyaltyTransaction).values(id=uuid4(), booking_id=first["id"], customer_id=customer, points=1, created_at=now), "23505")
        connection.execute(insert(RoomActivityPeriod).values(id=uuid4(), room_id=room, start_date=date(2030, 1, 1), end_date=date(2030, 1, 3)))
        connection.execute(insert(RoomActivityPeriod).values(id=uuid4(), room_id=room, start_date=date(2030, 1, 3), end_date=None))
        expect_sqlstate(connection, insert(RoomActivityPeriod).values(id=uuid4(), room_id=room, start_date=date(2030, 1, 2), end_date=date(2030, 1, 4)), "23P01")
        connection.rollback()


def test_concurrent_overlapping_bookings(engine):
    with engine.begin() as connection:
        customer, _, category, room, now = create_data(connection)
    barrier = Barrier(2, timeout=5)

    def insert_booking():
        try:
            with engine.begin() as connection:
                connection.execute(text("SET LOCAL statement_timeout = '5s'"))
                barrier.wait()
                connection.execute(insert(Booking).values(**booking(customer, category, room, now, date(2031, 1, 1), date(2031, 1, 3))))
            return "committed"
        except DBAPIError as exc:
            return exc.orig.sqlstate

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(insert_booking) for _ in range(2)]
        outcomes = [future.result(timeout=12) for future in futures]
    assert sorted(outcomes) == ["23P01", "committed"]
