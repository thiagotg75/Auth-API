import os

SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
# Precisa ser definido ANTES de importar app.main, pois a app cria as
# tabelas no import usando a engine configurada em app.database.
os.environ["DATABASE_URL"] = SQLALCHEMY_DATABASE_URL

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def test_register_and_login():
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "test@example.com", "password": "SenhaForte123", "full_name": "Teste"},
    )
    assert response.status_code == 201
    assert response.json()["email"] == "test@example.com"

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "test@example.com", "password": "SenhaForte123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["access_token"] is not None
    assert data["refresh_token"] is not None


def test_login_wrong_password():
    client.post(
        "/api/v1/auth/register",
        json={"email": "test2@example.com", "password": "SenhaForte123"},
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "test2@example.com", "password": "senhaerrada"},
    )
    assert response.status_code == 401


def test_refresh_token_flow():
    client.post(
        "/api/v1/auth/register",
        json={"email": "test3@example.com", "password": "SenhaForte123"},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "test3@example.com", "password": "SenhaForte123"},
    )
    refresh_token = login.json()["refresh_token"]

    response = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_token}
    )
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_me_endpoint_requires_auth():
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
