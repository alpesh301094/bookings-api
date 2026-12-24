from datetime import timedelta

from fastapi.testclient import TestClient

from app.models import User
from app.security import create_access_token
from tests.conftest import TestingSession

PASSWORD = "correct-horse-battery"


def register(client: TestClient, email: str = "alpesh@example.com", **extra) -> dict:
    body = {"email": email, "full_name": "Alpesh Patel", "password": PASSWORD, **extra}
    response = client.post("/auth/register", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def login(
    client: TestClient, email: str = "alpesh@example.com", password: str = PASSWORD
):
    return client.post("/auth/login", data={"username": email, "password": password})


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_register_returns_user_without_password(client: TestClient) -> None:
    user = register(client)
    assert user["email"] == "alpesh@example.com"
    assert user["role"] == "guest"
    assert user["is_active"] is True
    assert "password" not in user
    assert "hashed_password" not in user


def test_register_normalizes_email(client: TestClient) -> None:
    assert register(client, "  Alpesh@Example.COM ")["email"] == "alpesh@example.com"
    assert login(client, "ALPESH@example.com").status_code == 200


def test_duplicate_email_is_409(client: TestClient) -> None:
    register(client)
    body = {"email": "ALPESH@example.com", "full_name": "X", "password": PASSWORD}
    assert client.post("/auth/register", json=body).status_code == 409


def test_short_password_is_422(client: TestClient) -> None:
    body = {"email": "a@example.com", "full_name": "A", "password": "short"}
    assert client.post("/auth/register", json=body).status_code == 422


def test_client_cannot_choose_its_own_role(client: TestClient) -> None:
    assert register(client, role="admin")["role"] == "guest"


def test_password_is_stored_as_a_hash(client: TestClient) -> None:
    register(client)
    with TestingSession() as session:
        stored = session.query(User).one().hashed_password
    assert stored != PASSWORD
    assert PASSWORD not in stored
    assert stored.startswith("$argon2")


def test_same_password_gives_different_hashes(client: TestClient) -> None:
    register(client, "a@example.com")
    register(client, "b@example.com")
    with TestingSession() as session:
        hashes = {u.hashed_password for u in session.query(User).all()}
    assert len(hashes) == 2  # a random salt for every password


def test_login_returns_a_token(client: TestClient) -> None:
    register(client)
    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"].count(".") == 2  # header.payload.signature


def test_wrong_password_and_unknown_email_look_the_same(client: TestClient) -> None:
    register(client)
    wrong = login(client, password="wrong-password-123")
    unknown = login(client, "nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.headers["www-authenticate"] == "Bearer"


def test_me_with_valid_token(client: TestClient) -> None:
    register(client)
    token = login(client).json()["access_token"]
    response = client.get("/auth/me", headers=auth_header(token))
    assert response.status_code == 200
    assert response.json()["email"] == "alpesh@example.com"


def test_me_without_token_is_401(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401


def test_anonymous_users_get_401(client: TestClient) -> None:
    assert client.get("/guests/999").status_code == 401
    assert client.get("/bookings/999").status_code == 401
    assert client.patch("/bookings/999", json={}).status_code == 401


def test_403_is_checked_before_404_for_delete(client: TestClient) -> None:
    user = register(client)
    token = create_access_token(user["id"])
    response = client.delete(
        "/bookings/999",
        headers=auth_header(token),
    )
    assert response.status_code == 403


def test_me_with_garbage_token_is_401(client: TestClient) -> None:
    assert client.get("/auth/me", headers=auth_header("not.a.token")).status_code == 401


def test_me_with_tampered_token_is_401(client: TestClient) -> None:
    register(client)
    token = login(client).json()["access_token"]
    header, payload, signature = token.split(".")
    tampered = f"{header}.{payload}.{'A' * len(signature)}"
    assert client.get("/auth/me", headers=auth_header(tampered)).status_code == 401


def test_expired_token_is_401(client: TestClient) -> None:
    user = register(client)
    token = create_access_token(user["id"], expires_delta=timedelta(seconds=-5))
    assert client.get("/auth/me", headers=auth_header(token)).status_code == 401


def test_token_of_a_deleted_user_is_401(client: TestClient) -> None:
    user = register(client)
    token = create_access_token(user["id"])
    with TestingSession() as session:
        session.delete(session.get(User, user["id"]))
        session.commit()
    assert client.get("/auth/me", headers=auth_header(token)).status_code == 401


def test_inactive_user_cannot_log_in_or_use_old_token(client: TestClient) -> None:
    user = register(client)
    token = login(client).json()["access_token"]
    with TestingSession() as session:
        session.get(User, user["id"]).is_active = False
        session.commit()
    assert login(client).status_code == 401
    assert client.get("/auth/me", headers=auth_header(token)).status_code == 401
