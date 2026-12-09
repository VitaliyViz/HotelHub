"""Seed sample catalog data without overwriting existing records."""

import base64
import hashlib
import hmac
import os
from datetime import datetime, timezone
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import make_url

from app.config import settings
from app.infrastructure.database import create_session_factory
from app.infrastructure.models import AdditionalService, Amenity, Room, RoomActivityPeriod, RoomAmenity, RoomCategory, User


def seed_id(name: str):
    return uuid5(NAMESPACE_URL, "https://hotelhub.local/seed/" + name)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return "scrypt$16384$8$1$" + base64.b64encode(salt).decode("ascii") + "$" + base64.b64encode(digest).decode("ascii")


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, n, r, p, salt, expected = stored.split("$")
        if (algorithm, n, r, p) != ("scrypt", "16384", "8", "1"):
            return False
        salt_bytes = base64.b64decode(salt, validate=True)
        expected_bytes = base64.b64decode(expected, validate=True)
        if len(salt_bytes) != 16 or len(expected_bytes) != 32:
            return False
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt_bytes, n=16384, r=8, p=1, dklen=32)
        return hmac.compare_digest(actual, expected_bytes)
    except (ValueError, TypeError):
        return False


def seed_database(session_factory, password: str) -> None:
    if not password:
        raise ValueError("DEMO_ADMIN_PASSWORD must be set locally")
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Europe/Kyiv")).date()
    with session_factory.begin() as session:
        categories = [("Economy", "1800.00"), ("Standard", "2600.00"), ("Suite", "4200.00")]
        category_ids = {}
        for name, rate in categories:
            session.execute(insert(RoomCategory).values(id=seed_id("category/" + name), name=name, description=f"{name} room category", base_nightly_rate=Decimal(rate)).on_conflict_do_nothing())
            category_ids[name] = session.scalar(select(RoomCategory.id).where(RoomCategory.name == name))
        amenity_ids = {}
        for name in ("Wi-Fi", "Air conditioning", "Breakfast available"):
            session.execute(insert(Amenity).values(id=seed_id("amenity/" + name), name=name).on_conflict_do_nothing())
            amenity_ids[name] = session.scalar(select(Amenity.id).where(Amenity.name == name))
        for index, (category, _) in enumerate(categories):
            for number in range(1, 4):
                room_number = f"{index + 1}0{number}"
                room_id = seed_id("room/" + room_number)
                result = session.execute(insert(Room).values(id=room_id, category_id=category_ids[category], number=room_number, capacity=2 if index < 2 else 3, description=f"A comfortable {category.lower()} room for a relaxing stay.", photo_references=[f"/images/rooms/{category.lower()}.jpg"], is_active=True, created_at=now).on_conflict_do_nothing().returning(Room.id)).scalar_one_or_none()
                if result is not None:
                    session.add(RoomActivityPeriod(id=seed_id("activity/" + room_number), room_id=room_id, start_date=today, end_date=None))
                    for amenity_id in amenity_ids.values():
                        session.execute(insert(RoomAmenity).values(room_id=room_id, amenity_id=amenity_id).on_conflict_do_nothing())
        for kind, description, price in (("meals", "Breakfast", "400.00"), ("transfer", "Airport transfer", "900.00"), ("spa", "SPA session", "1200.00")):
            session.execute(insert(AdditionalService).values(id=seed_id("service/" + kind), type=kind, description=description, unit_price=Decimal(price), is_active=True).on_conflict_do_nothing())
        admin_email = "admin@hotelhub.local"
        existing = session.scalar(select(User).where(func.lower(User.email) == admin_email))
        if existing is None:
            session.execute(insert(User).values(id=seed_id("demo-admin"), name="Demo Administrator", email=admin_email, password_hash=hash_password(password), role="Administrator", created_at=now).on_conflict_do_nothing())
        elif existing.role != "Administrator":
            raise ValueError("Demo administrator email belongs to a non-administrator account")


def main() -> None:
    password = settings.demo_admin_password
    if password is None:
        raise SystemExit("Set DEMO_ADMIN_PASSWORD in backend/.env before seeding")
    if not settings.database_url or make_url(settings.database_url).database not in {"hotelhub_dev", "hotelhub_test"}:
        raise SystemExit("Seed is restricted to hotelhub_dev or hotelhub_test")
    seed_database(create_session_factory(), password.get_secret_value())
    print("Seed completed. Existing records were not overwritten.")


if __name__ == "__main__":
    main()
