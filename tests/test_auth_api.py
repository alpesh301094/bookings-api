import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User
from app.routers import auth
from app.security import DUMMY_HASH, decode_access_token

# Tests never use the real secret from .env
os.environ.setdefault("SECRET_KEY", "test-secret-key-only-for-tests-0123456789")


def register_user(client: TestClient, email: str = "person@example.com") -> dict:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "Test Person",
            "password": "correct-password",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_login_accepts_oauth2_form_and_normalizes_email(
    client: TestClient,
) -> None:
    user = register_user(client, "Person@Example.com")

    response = client.post(
        "/auth/login",
        data={"username": "  PERSON@EXAMPLE.COM ", "password": "correct-password"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert decode_access_token(body["access_token"]) == user["id"]


@pytest.mark.parametrize("failure", ["unknown", "wrong-password", "inactive"])
def test_login_failures_use_the_same_unauthorized_response(
    client: TestClient,
    db_session: Session,
    failure: str,
) -> None:
    email = "unknown@example.com"
    password = "correct-password"

    if failure != "unknown":
        user_data = register_user(client)
        email = user_data["email"]
        if failure == "wrong-password":
            password = "incorrect-password"
        else:
            user = db_session.get(User, user_data["id"])
            assert user is not None
            user.is_active = False
            db_session.commit()

    response = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password"}
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_verifies_dummy_hash_for_unknown_email(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str]] = []

    def record_verification(plain: str, hashed: str) -> bool:
        calls.append((plain, hashed))
        return False

    monkeypatch.setattr(auth, "verify_password", record_verification)

    response = client.post(
        "/auth/login",
        data={"username": "missing@example.com", "password": "some-password"},
    )

    assert response.status_code == 401
    assert calls == [("some-password", DUMMY_HASH)]


def test_get_me_requires_auth_and_returns_current_user(
    client: TestClient,
) -> None:
    unauthorized = client.get("/auth/me")
    assert unauthorized.status_code == 401
    assert unauthorized.headers["www-authenticate"] == "Bearer"

    user = register_user(client)
    login_response = client.post(
        "/auth/login",
        data={"username": user["email"], "password": "correct-password"},
    )
    token = login_response.json()["access_token"]
    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": "guest",
        "is_active": True,
    }
    assert "hashed_password" not in response.json()
    assert client.get("/openapi.json").json()["paths"]["/auth/me"]["get"]["security"]
