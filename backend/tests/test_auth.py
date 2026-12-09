from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import secrets

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import get_session, require_administrator, require_customer
from app.config import settings
from app.infrastructure.models import User
from app.infrastructure.security import hash_password, jwt_secret, verify_password
from app.infrastructure.seed import seed_database
from app.main import app


@pytest.fixture
def client():
    if not settings.test_database_url:
        pytest.skip("TEST_DATABASE_URL is required")
    url = make_url(settings.test_database_url)
    if url.drivername != "postgresql+psycopg" or url.database != "hotelhub_test":
        pytest.fail("Authentication tests require the dedicated hotelhub_test database")
    engine = create_engine(settings.test_database_url, connect_args={"connect_timeout": 5})
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    test_app = FastAPI()
    test_app.include_router(app.router)
    test_app.exception_handlers.update(app.exception_handlers)

    @test_app.get("/test/admin")
    def admin(user=Depends(require_administrator)):
        return {"role": user.role}

    @test_app.get("/test/customer")
    def customer(user=Depends(require_customer)):
        return {"role": user.role}

    def test_session():
        with factory() as session:
            yield session

    test_app.dependency_overrides[get_session] = test_session
    prefix = f"auth-{uuid4().hex}"
    with TestClient(test_app) as test_client:
        yield test_client, factory, prefix
    with factory.begin() as session:
        session.execute(delete(User).where(User.email.like(prefix + "%@example.com")))
    engine.dispose()


def register(client, email, password):
    return client.post("/api/v1/auth/register", json={"name": "  Hotel Guest  ", "email": email, "password": password})


def test_password_hash_round_trip():
    password = secrets.token_urlsafe(20)
    encoded = hash_password(password)
    assert encoded.startswith("scrypt$16384$8$1$")
    assert verify_password(password, encoded)
    assert not verify_password(password + "x", encoded)
    assert not verify_password(password, "invalid")


def test_registration_login_and_me(client):
    http, _, prefix = client
    email = prefix + "@example.com"
    password = secrets.token_urlsafe(20)
    response = register(http, email.upper(), password)
    assert response.status_code == 201
    user = response.json()
    assert user["email"] == email and user["role"] == "Customer" and user["name"] == "Hotel Guest"
    assert "password_hash" not in user and "password" not in user
    assert register(http, email, password).status_code == 409
    login = http.post("/api/v1/auth/login", json={"email": email.upper(), "password": password})
    assert login.status_code == 200 and login.json()["token_type"] == "bearer"
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    me = http.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200 and me.json() == user
    assert http.get("/test/customer", headers=headers).status_code == 200
    assert http.get("/test/admin", headers=headers).status_code == 403
    assert http.post("/api/v1/auth/login", json={"email": email, "password": password + "x"}).status_code == 401
    assert http.post("/api/v1/auth/login", json={"email": prefix + "-missing@example.com", "password": password}).status_code == 401


@pytest.mark.parametrize("payload", [
    {"name": " ", "email": "invalid", "password": "x"},
    {"name": "Guest", "email": "guest@example.com", "password": ""},
    {"name": "Guest", "email": "guest@example.com", "password": "x", "role": "Administrator"},
])
def test_registration_rejects_invalid_input(client, payload):
    response = client[0].post("/api/v1/auth/register", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert all("input" not in detail for detail in response.json()["error"]["details"])


def test_tokens_and_forged_role(client):
    http, _, prefix = client
    password = secrets.token_urlsafe(20)
    user = register(http, prefix + "@example.com", password).json()
    expired = jwt.encode({"sub": user["id"], "exp": datetime.now(timezone.utc) - timedelta(seconds=1)}, jwt_secret(), algorithm="HS256")
    missing_claim = jwt.encode({"sub": user["id"]}, jwt_secret(), algorithm="HS256")
    forged = jwt.encode({"sub": user["id"], "exp": datetime.now(timezone.utc) + timedelta(minutes=1), "role": "Administrator"}, jwt_secret(), algorithm="HS256")
    wrong_key = jwt.encode({"sub": user["id"], "exp": datetime.now(timezone.utc) + timedelta(minutes=1)}, secrets.token_urlsafe(48), algorithm="HS256")
    for headers in ({}, {"Authorization": "Bearer broken"}, {"Authorization": "Basic bad"}, {"Authorization": "Bearer " + expired}, {"Authorization": "Bearer " + missing_claim}, {"Authorization": "Bearer " + wrong_key}):
        response = http.get("/api/v1/auth/me", headers=headers)
        assert response.status_code == 401 and response.json()["error"]["code"] == "unauthorized"
    assert http.get("/test/admin", headers={"Authorization": "Bearer " + forged}).status_code == 403


def test_seeded_administrator_login(client):
    http, factory, _ = client
    if settings.demo_admin_password is None:
        pytest.skip("DEMO_ADMIN_PASSWORD is required to verify seeded administrator")
    password = settings.demo_admin_password.get_secret_value()
    seed_database(factory, password)
    response = http.post("/api/v1/auth/login", json={"email": "admin@hotelhub.local", "password": password})
    assert response.status_code == 200
    headers = {"Authorization": "Bearer " + response.json()["access_token"]}
    assert http.get("/test/admin", headers=headers).status_code == 200
    assert http.get("/test/customer", headers=headers).status_code == 403
    me = http.get("/api/v1/auth/me", headers=headers).json()
    assert me["role"] == "Administrator" and "password_hash" not in me


def test_concurrent_duplicate_registration(client):
    http, _, prefix = client
    email = prefix + "-race@example.com"
    password = secrets.token_urlsafe(20)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: register(http, email, password).status_code, range(2)))
    assert sorted(results) == [201, 409]


def test_swagger_bearer_scheme(client):
    schema = client[0].get("/openapi.json").json()
    assert schema["components"]["securitySchemes"]["BearerAuth"]["scheme"] == "bearer"
    assert schema["paths"]["/api/v1/auth/me"]["get"]["security"] == [{"BearerAuth": []}]
