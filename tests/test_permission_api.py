from itertools import count

import pytest
from fastapi.testclient import TestClient

email_numbers = count(1)

BOOKING = {
    "guest_id": 1,
    "room_number": 204,
    "check_in": "2027-01-10",
    "check_out": "2027-01-13",
    "nightly_rate": 100,
}


def new_guest_record(api: TestClient, email: str = "g@example.com") -> int:
    response = api.post("/guests", json={"name": "Alpesh", "email": email})
    assert response.status_code == 201
    return response.json()["id"]


def new_booking(api: TestClient, **overrides) -> dict:
    guest_id = overrides.pop("guest_id", None) or new_guest_record(
        api, f"guest{next(email_numbers)}@example.com"
    )
    body = {**BOOKING, "guest_id": guest_id, **overrides}
    response = api.post("/bookings", json=body)
    assert response.status_code == 201, response.text
    return response.json()


# ---------- 401: not logged in ----------


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("get", "/bookings"),
        ("post", "/bookings"),
        ("get", "/bookings/1"),
        ("patch", "/bookings/1"),
        ("delete", "/bookings/1"),
        ("post", "/guests"),
        ("get", "/guests/1"),
    ],
)
def test_anonymous_users_get_401(client: TestClient, method: str, url: str) -> None:
    assert client.request(method, url).status_code == 401


def test_root_and_docs_stay_public(client: TestClient) -> None:
    assert client.get("/").status_code == 200
    assert client.get("/docs").status_code == 200


# ---------- roles ----------


def test_guest_cannot_read_guest_records(
    guest_client: TestClient, staff_client: TestClient
) -> None:
    guest_id = new_guest_record(guest_client)
    assert guest_client.get(f"/guests/{guest_id}").status_code == 403
    assert staff_client.get(f"/guests/{guest_id}").status_code == 200


def test_only_admin_can_delete(
    guest_client: TestClient, staff_client: TestClient, admin_client: TestClient
) -> None:
    booking = new_booking(guest_client)
    url = f"/bookings/{booking['id']}"
    assert guest_client.delete(url).status_code == 403
    assert staff_client.delete(url).status_code == 403
    assert admin_client.delete(url).status_code == 204


def test_403_is_checked_before_404_for_delete(guest_client: TestClient) -> None:
    assert guest_client.delete("/bookings/999").status_code == 403


# ---------- ownership ----------


def test_booking_records_who_created_it(guest_client: TestClient) -> None:
    me = guest_client.get("/auth/me").json()
    assert new_booking(guest_client)["created_by_id"] == me["id"]


def test_guest_sees_only_own_bookings(
    guest_client: TestClient, other_guest_client: TestClient, staff_client: TestClient
) -> None:
    new_booking(guest_client, room_number=101)
    new_booking(other_guest_client, room_number=102)
    new_booking(staff_client, room_number=103)

    mine = guest_client.get("/bookings").json()
    assert mine["total"] == 1
    assert mine["items"][0]["room_number"] == 101
    assert other_guest_client.get("/bookings").json()["total"] == 1
    assert staff_client.get("/bookings").json()["total"] == 3


def test_guest_gets_404_for_someone_elses_booking(
    guest_client: TestClient, other_guest_client: TestClient
) -> None:
    booking = new_booking(guest_client)
    url = f"/bookings/{booking['id']}"
    assert other_guest_client.get(url).status_code == 404
    assert other_guest_client.patch(url, json={"notes": "hacked"}).status_code == 404
    assert guest_client.get(url).status_code == 200


def test_staff_can_open_any_booking(
    guest_client: TestClient, staff_client: TestClient
) -> None:
    booking = new_booking(guest_client)
    assert staff_client.get(f"/bookings/{booking['id']}").status_code == 200


def test_filters_cannot_be_used_to_see_other_bookings(
    guest_client: TestClient, other_guest_client: TestClient
) -> None:
    new_booking(other_guest_client, room_number=102)
    assert guest_client.get("/bookings?room_number=102").json()["total"] == 0


# ---------- what a guest may change ----------


def test_guest_can_edit_dates_and_notes_of_own_booking(
    guest_client: TestClient,
) -> None:
    booking = new_booking(guest_client)
    response = guest_client.patch(
        f"/bookings/{booking['id']}",
        json={"check_out": "2027-01-14", "notes": "late arrival"},
    )
    assert response.status_code == 200
    assert response.json()["nights"] == 4


def test_guest_can_cancel_own_booking(guest_client: TestClient) -> None:
    booking = new_booking(guest_client)
    response = guest_client.patch(
        f"/bookings/{booking['id']}", json={"status": "cancelled"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


@pytest.mark.parametrize(
    "change",
    [
        {"status": "confirmed"},
        {"nightly_rate": 1},
        {"room_number": 999},
    ],
)
def test_guest_cannot_change_status_price_or_room(
    guest_client: TestClient, change: dict
) -> None:
    booking = new_booking(guest_client)
    response = guest_client.patch(f"/bookings/{booking['id']}", json=change)
    assert response.status_code == 403


def test_staff_can_confirm_and_change_price(
    guest_client: TestClient, staff_client: TestClient
) -> None:
    booking = new_booking(guest_client)
    response = staff_client.patch(
        f"/bookings/{booking['id']}", json={"status": "confirmed", "nightly_rate": 90}
    )
    assert response.status_code == 200
    assert response.json()["total_price"] == 270.0


def test_role_changes_take_effect_at_once(client: TestClient) -> None:
    from sqlalchemy import update

    from app.models import User
    from tests.conftest import TestingSession, logged_in_client

    api = logged_in_client("staff", "promote@example.com")
    assert api.get("/guests/1").status_code in (200, 404)  # staff may look
    with TestingSession() as session:
        session.execute(update(User).values(role="guest"))
        session.commit()
    assert api.get("/guests/1").status_code == 403  # same token, new role
