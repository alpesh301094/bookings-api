from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.models import Booking, Guest, User
from app.security import create_access_token
from tests.conftest import TestingSession


def make_guest(client: TestClient, email: str = "a@example.com") -> int:
    response = client.post("/guests", json={"name": "Alpesh", "email": email})
    assert response.status_code == 201
    return response.json()["id"]


def booking_body(guest_id: int, **overrides) -> dict:
    body = {
        "guest_id": guest_id,
        "room_number": 204,
        "check_in": "2027-01-10",
        "check_out": "2027-01-13",
        "nightly_rate": 100.50,
    }
    return {**body, **overrides}


def make_booking(client: TestClient, guest_id: int, **overrides) -> dict:
    response = client.post("/bookings", json=booking_body(guest_id, **overrides))
    assert response.status_code == 201, response.text
    return response.json()


def test_booking_manager_page_is_served(client: TestClient) -> None:
    response = client.get("/ui")
    assert response.status_code == 200
    assert "Hotel Manager" in response.text
    assert "request(`/bookings?page=" in response.text


def test_create_guest_and_duplicate_email(client: TestClient) -> None:
    make_guest(client)
    response = client.post("/guests", json={"name": "Other", "email": "a@example.com"})
    assert response.status_code == 409


def test_bad_email_is_422(client: TestClient) -> None:
    response = client.post("/guests", json={"name": "X", "email": "not-an-email"})
    assert response.status_code == 422


def test_create_booking_calculates_nights_and_total(client: TestClient) -> None:
    guest_id = make_guest(client)
    body = make_booking(client, guest_id)
    assert body["nights"] == 3
    assert body["total_price"] == 301.5
    assert body["status"] == "pending"
    assert body["created_by_id"] is None
    assert body["created_at"] and body["updated_at"]


def test_booking_needs_existing_guest(client: TestClient) -> None:
    response = client.post("/bookings", json=booking_body(99))
    assert response.status_code == 404


def test_checkout_must_be_after_checkin(client: TestClient) -> None:
    guest_id = make_guest(client)
    response = client.post(
        "/bookings", json=booking_body(guest_id, check_out="2027-01-10")
    )
    assert response.status_code == 422


def test_rate_with_too_many_decimals_is_422(client: TestClient) -> None:
    guest_id = make_guest(client)
    response = client.post(
        "/bookings", json=booking_body(guest_id, nightly_rate=10.999)
    )
    assert response.status_code == 422


def test_overlapping_booking_is_409(client: TestClient) -> None:
    guest_id = make_guest(client)
    make_booking(client, guest_id)
    clash = client.post(
        "/bookings",
        json=booking_body(guest_id, check_in="2027-01-12", check_out="2027-01-15"),
    )
    assert clash.status_code == 409


def test_back_to_back_and_other_room_are_allowed(client: TestClient) -> None:
    guest_id = make_guest(client)
    make_booking(client, guest_id)
    make_booking(client, guest_id, check_in="2027-01-13", check_out="2027-01-15")
    make_booking(client, guest_id, room_number=205)


def test_cancelled_booking_frees_the_room(client: TestClient) -> None:
    guest_id = make_guest(client)
    first = make_booking(client, guest_id)
    client.patch(f"/bookings/{first['id']}", json={"status": "cancelled"})
    make_booking(client, guest_id)


def test_guest_patch_is_limited_to_dates_notes_and_cancellation(
    client: TestClient,
) -> None:
    with TestingSession() as session:
        owner = User(
            email="patch-owner@example.com",
            full_name="Owner",
            hashed_password="unused",
        )
        guest = Guest(name="Guest", email="patch-guest@example.com")
        session.add_all([owner, guest])
        session.flush()
        booking = Booking(
            guest_id=guest.id,
            created_by_id=owner.id,
            room_number=204,
            check_in=date(2027, 1, 10),
            check_out=date(2027, 1, 13),
            nightly_rate=Decimal("100.00"),
        )
        session.add(booking)
        session.commit()
        booking_id = booking.id
        owner_id = owner.id

    headers = {
        "Authorization": f"Bearer {create_access_token(owner_id)}",
    }
    for changes in (
        {"nightly_rate": 1.0},
        {"room_number": 205},
        {"status": "confirmed"},
    ):
        response = client.patch(
            f"/bookings/{booking_id}", json=changes, headers=headers
        )
        assert response.status_code == 403

    response = client.patch(
        f"/bookings/{booking_id}",
        json={"check_in": "2027-01-11", "notes": "late arrival"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["check_in"] == "2027-01-11"
    assert response.json()["notes"] == "late arrival"

    response = client.patch(
        f"/bookings/{booking_id}", json={"status": "cancelled"}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_patch_changes_only_sent_fields(client: TestClient) -> None:
    guest_id = make_guest(client)
    booking = make_booking(client, guest_id)
    response = client.patch(
        f"/bookings/{booking['id']}",
        json={"status": "confirmed", "notes": "late arrival"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "confirmed"
    assert body["notes"] == "late arrival"
    assert body["room_number"] == 204
    assert body["check_in"] == "2027-01-10"


def test_patch_can_clear_a_field_with_null(client: TestClient) -> None:
    guest_id = make_guest(client)
    booking = make_booking(client, guest_id, notes="vip")
    response = client.patch(f"/bookings/{booking['id']}", json={"notes": None})
    assert response.json()["notes"] is None


def test_patch_checks_merged_dates(client: TestClient) -> None:
    guest_id = make_guest(client)
    booking = make_booking(client, guest_id)
    response = client.patch(
        f"/bookings/{booking['id']}", json={"check_out": "2027-01-09"}
    )
    assert response.status_code == 422


def test_patch_does_not_clash_with_itself(client: TestClient) -> None:
    guest_id = make_guest(client)
    booking = make_booking(client, guest_id)
    response = client.patch(
        f"/bookings/{booking['id']}", json={"check_out": "2027-01-14"}
    )
    assert response.status_code == 200
    assert response.json()["nights"] == 4


def test_patch_into_another_booking_is_409(client: TestClient) -> None:
    guest_id = make_guest(client)
    make_booking(client, guest_id)
    other = make_booking(
        client, guest_id, check_in="2027-02-01", check_out="2027-02-03"
    )
    response = client.patch(
        f"/bookings/{other['id']}",
        json={"check_in": "2027-01-11", "check_out": "2027-01-12"},
    )
    assert response.status_code == 409


def test_soft_delete(client: TestClient) -> None:
    guest_id = make_guest(client)
    booking = make_booking(client, guest_id)
    assert client.delete(f"/bookings/{booking['id']}").status_code == 204
    assert client.get(f"/bookings/{booking['id']}").status_code == 404
    assert client.get("/bookings").json()["total"] == 0
    assert client.delete(f"/bookings/{booking['id']}").status_code == 404


def test_list_pagination_and_filters(client: TestClient) -> None:
    guest_id = make_guest(client)
    for day in range(1, 8):
        make_booking(
            client,
            guest_id,
            room_number=100 + day,
            check_in=f"2027-03-{day:02d}",
            check_out=f"2027-03-{day + 1:02d}",
        )
    page1 = client.get("/bookings?per_page=3").json()
    assert (page1["total"], page1["page"], len(page1["items"])) == (7, 1, 3)
    page3 = client.get("/bookings?per_page=3&page=3").json()
    assert len(page3["items"]) == 1
    assert len(client.get("/bookings?room_number=103").json()["items"]) == 1
    assert client.get("/bookings?check_in_from=2027-03-05").json()["total"] == 3
    assert client.get("/bookings?status=confirmed").json()["total"] == 0


def test_list_bookings_requires_login_and_limits_guest_to_own_bookings(
    client: TestClient,
) -> None:
    assert client.get("/bookings").status_code == 401

    with TestingSession() as session:
        owner = User(
            email="owner@example.com",
            full_name="Owner",
            hashed_password="unused",
        )
        other_owner = User(
            email="other@example.com",
            full_name="Other",
            hashed_password="unused",
        )
        staff = User(
            email="staff@example.com",
            full_name="Staff",
            hashed_password="unused",
            role="staff",
        )
        guest = Guest(name="Guest", email="guest@example.com")
        session.add_all([owner, other_owner, staff, guest])
        session.flush()
        session.add_all(
            [
                Booking(
                    guest_id=guest.id,
                    created_by_id=owner.id,
                    room_number=101,
                    check_in=date(2027, 1, 10),
                    check_out=date(2027, 1, 12),
                    nightly_rate=Decimal("100.00"),
                ),
                Booking(
                    guest_id=guest.id,
                    created_by_id=other_owner.id,
                    room_number=102,
                    check_in=date(2027, 1, 10),
                    check_out=date(2027, 1, 12),
                    nightly_rate=Decimal("100.00"),
                ),
            ]
        )
        session.commit()
        owner_id = owner.id
        staff_id = staff.id

    owner_response = client.get(
        "/bookings",
        headers={"Authorization": f"Bearer {create_access_token(owner_id)}"},
    )
    assert owner_response.status_code == 200
    assert owner_response.json()["total"] == 1
    assert len(owner_response.json()["items"]) == 1

    staff_response = client.get(
        "/bookings",
        headers={"Authorization": f"Bearer {create_access_token(staff_id)}"},
    )
    assert staff_response.status_code == 200
    assert staff_response.json()["total"] == 2
    assert len(staff_response.json()["items"]) == 2


@pytest.mark.parametrize(
    "query", ["page=0", "per_page=0", "per_page=101", "status=banana"]
)
def test_bad_list_params_are_422(client: TestClient, query: str) -> None:
    assert client.get(f"/bookings?{query}").status_code == 422


def test_list_dates_are_in_order(client: TestClient) -> None:
    guest_id = make_guest(client)
    make_booking(client, guest_id, check_in="2027-05-10", check_out="2027-05-12")
    make_booking(
        client, guest_id, room_number=300, check_in="2027-04-01", check_out="2027-04-02"
    )
    items = client.get("/bookings").json()["items"]
    assert [i["check_in"] for i in items] == ["2027-04-01", "2027-05-10"]
