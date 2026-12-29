import logging

import pytest
from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app


def test_response_has_a_request_id(client: TestClient) -> None:
    response = client.get("/")
    assert len(response.headers["x-request-id"]) >= 8


def test_safe_request_id_from_client_is_kept(client: TestClient) -> None:
    response = client.get("/", headers={"X-Request-ID": "abc-123"})
    assert response.headers["x-request-id"] == "abc-123"


def test_unsafe_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/", headers={"X-Request-ID": "bad id\twith spaces"})
    assert response.headers["x-request-id"] != "bad id\twith spaces"


def test_404_body_contains_request_id(client: TestClient) -> None:
    response = client.get("/nope", headers={"X-Request-ID": "req-404"})
    assert response.status_code == 404
    assert response.json()["request_id"] == "req-404"
    assert "detail" in response.json()


def test_422_body_contains_request_id(client: TestClient) -> None:
    response = client.post("/auth/register", json={"email": "x"})
    assert response.status_code == 422
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert isinstance(response.json()["detail"], list)


def test_401_keeps_www_authenticate(client: TestClient) -> None:
    response = client.get("/bookings")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_500_hides_details_and_has_request_id(client: TestClient) -> None:
    def broken_db():
        raise RuntimeError("secret database password is hunter2")

    app.dependency_overrides[get_db] = broken_db
    try:
        with TestClient(app, raise_server_exceptions=False) as c:
            response = c.post(
                "/auth/register",
                json={
                    "email": "error@example.com",
                    "full_name": "Error Test",
                    "password": "correct-horse-battery",
                },
                headers={"X-Request-ID": "req-500"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert response.status_code == 500
    assert response.json() == {
        "detail": "Internal server error",
        "request_id": "req-500",
    }
    assert "hunter2" not in response.text
    assert response.headers["x-request-id"] == "req-500"


def test_request_is_logged_with_id(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    logging.getLogger("app").propagate = True
    with caplog.at_level(logging.INFO, logger="app"):
        client.get("/", headers={"X-Request-ID": "log-me"})
    logging.getLogger("app").propagate = False
    assert any("GET / done" in r.getMessage() for r in caplog.records)
