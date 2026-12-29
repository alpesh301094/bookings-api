import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["SECRET_KEY"] = "test-only-secret-key-that-is-long-enough-for-hmac-sha256"

from app.db import get_db
from app.main import app
from app.models import Base, User
from app.security import create_access_token, hash_password

test_engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(test_engine)

# Hashing is slow on purpose, so we do it once for all test users.
PASSWORD_HASH = hash_password("correct-horse-battery")


@pytest.fixture(autouse=True)
def fresh_database() -> Iterator[None]:
    Base.metadata.create_all(test_engine)
    yield
    Base.metadata.drop_all(test_engine)


def override_get_db() -> Iterator[Session]:
    with TestingSession() as session:
        yield session


@pytest.fixture
def client() -> Iterator[TestClient]:
    """A client that is NOT logged in."""
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_user(role: str, email: str) -> User:
    with TestingSession() as session:
        user = User(
            email=email,
            full_name=role.title(),
            hashed_password=PASSWORD_HASH,
            role=role,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user


def logged_in_client(role: str, email: str) -> TestClient:
    user = make_user(role, email)
    token = create_access_token(user.id)
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


@pytest.fixture
def guest_client(client: TestClient) -> TestClient:
    return logged_in_client("guest", "guest@example.com")


@pytest.fixture
def other_guest_client(client: TestClient) -> TestClient:
    return logged_in_client("guest", "other@example.com")


@pytest.fixture
def staff_client(client: TestClient) -> TestClient:
    return logged_in_client("staff", "staff@example.com")


@pytest.fixture
def admin_client(client: TestClient) -> TestClient:
    return logged_in_client("admin", "admin@example.com")
