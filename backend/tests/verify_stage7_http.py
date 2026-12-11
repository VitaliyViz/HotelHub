"""Exercise Stage 7 over TCP against the dedicated test database only."""
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from uuid import uuid4

import httpx
from sqlalchemy import create_engine, delete
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.infrastructure.models import AdditionalService, Room, RoomCategory, User
from app.infrastructure.security import create_access_token


def main():
    url = settings.test_database_url
    assert url and make_url(url).database == "hotelhub_test" and make_url(url).drivername == "postgresql+psycopg"
    engine = create_engine(url)
    factory = sessionmaker(bind=engine)
    user_id = uuid4()
    tag = uuid4().hex[:16]
    created = {}
    server = None
    try:
        with factory.begin() as session:
            session.add(User(id=user_id, name="HTTP verification", email=f"{tag}@example.test", password_hash="test", role="Administrator", created_at=datetime.now(timezone.utc)))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = os.environ.copy()
        env["DATABASE_URL"] = url
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", headers={"Authorization": "Bearer " + create_access_token(user_id)}, timeout=5) as client:
            for _ in range(100):
                try:
                    if client.get("/api/v1/health").status_code == 200:
                        break
                except httpx.ConnectError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("HTTP server did not start")
            root = "/api/v1/admin"
            def check(method, path, expected, **kwargs):
                response = client.request(method, root + path, **kwargs)
                assert response.status_code == expected, f"{method} {path}: {response.status_code}"
                print(f"{method} {path}: {response.status_code}")
                return response.json() if response.content else None
            category = check("POST", "/room-categories", 201, json={"name": tag, "description": "HTTP test", "base_nightly_rate": "12.00"})
            created["category"] = category["id"]
            service = check("POST", "/services", 201, json={"type": "spa", "description": tag, "unit_price": "10.00", "is_active": False})
            created["service"] = service["id"]
            room = check("POST", "/rooms", 201, json={"number": tag, "category_id": category["id"], "capacity": 2, "description": "HTTP test", "photo_references": [], "amenity_ids": [], "is_active": False})
            created["room"] = room["id"]
            for group, item in (("rooms", room), ("services", service), ("room-categories", category)):
                check("GET", "/" + group, 200)
                check("GET", f"/{group}/{item['id']}", 200)
                check("PATCH", f"/{group}/{item['id']}", 200, json={"description": "Updated"})
            check("GET", "/bookings", 200)
            for report in ("occupancy", "monthly-revenue", "category-popularity", "returning-customers"):
                check("GET", "/reports/" + report, 200, params={"start": "2000-01-01", "end": "2000-02-01"})
            for group, item in (("rooms", room), ("services", service), ("room-categories", category)):
                check("DELETE", f"/{group}/{item['id']}", 204)
    finally:
        if server:
            server.terminate()
            server.wait(timeout=10)
        with factory.begin() as session:
            if "room" in created:
                session.execute(delete(Room).where(Room.id == created["room"]))
            if "service" in created:
                session.execute(delete(AdditionalService).where(AdditionalService.id == created["service"]))
            if "category" in created:
                session.execute(delete(RoomCategory).where(RoomCategory.id == created["category"]))
            session.execute(delete(User).where(User.id == user_id))
        engine.dispose()


if __name__ == "__main__":
    main()
