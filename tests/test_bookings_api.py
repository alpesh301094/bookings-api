import pytest
from fastapi.testclient import TestClient


def make_guest(staff_client: TestClient, email: str = "a@example.com") -> int:
    response = staff_client.post("/guests", json={"name": "Alpesh", "email": email})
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


def make_booking(staff_client: TestClient, guest_id: int, **overrides) -> dict:
    response = staff_client.post("/bookings", json=booking_body(guest_id, **overrides))
    assert response.status_code == 201, response.text
    return response.json()


def test_create_guest_and_duplicate_email(staff_client: TestClient) -> None:
    make_guest(staff_client)
    response = staff_client.post(
        "/guests", json={"name": "Other", "email": "a@example.com"}
    )
    assert response.status_code == 409


def test_bad_email_is_422(staff_client: TestClient) -> None:
    response = staff_client.post("/guests", json={"name": "X", "email": "not-an-email"})
    assert response.status_code == 422


def test_create_booking_calculates_nights_and_total(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    body = make_booking(staff_client, guest_id)
    assert body["nights"] == 3
    assert body["total_price"] == 301.5
    assert body["status"] == "pending"
    assert body["created_at"] and body["updated_at"]


def test_booking_needs_existing_guest(staff_client: TestClient) -> None:
    response = staff_client.post("/bookings", json=booking_body(99))
    assert response.status_code == 404


def test_checkout_must_be_after_checkin(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    response = staff_client.post(
        "/bookings", json=booking_body(guest_id, check_out="2027-01-10")
    )
    assert response.status_code == 422


def test_rate_with_too_many_decimals_is_422(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    response = staff_client.post(
        "/bookings", json=booking_body(guest_id, nightly_rate=10.999)
    )
    assert response.status_code == 422


def test_overlapping_booking_is_409(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    make_booking(staff_client, guest_id)
    clash = staff_client.post(
        "/bookings",
        json=booking_body(guest_id, check_in="2027-01-12", check_out="2027-01-15"),
    )
    assert clash.status_code == 409


def test_back_to_back_and_other_room_are_allowed(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    make_booking(staff_client, guest_id)
    make_booking(staff_client, guest_id, check_in="2027-01-13", check_out="2027-01-15")
    make_booking(staff_client, guest_id, room_number=205)


def test_cancelled_booking_frees_the_room(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    first = make_booking(staff_client, guest_id)
    staff_client.patch(f"/bookings/{first['id']}", json={"status": "cancelled"})
    make_booking(staff_client, guest_id)


def test_patch_changes_only_sent_fields(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    booking = make_booking(staff_client, guest_id)
    response = staff_client.patch(
        f"/bookings/{booking['id']}",
        json={"status": "confirmed", "notes": "late arrival"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "confirmed"
    assert body["notes"] == "late arrival"
    assert body["room_number"] == 204
    assert body["check_in"] == "2027-01-10"


def test_patch_can_clear_a_field_with_null(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    booking = make_booking(staff_client, guest_id, notes="vip")
    response = staff_client.patch(f"/bookings/{booking['id']}", json={"notes": None})
    assert response.json()["notes"] is None


def test_patch_checks_merged_dates(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    booking = make_booking(staff_client, guest_id)
    response = staff_client.patch(
        f"/bookings/{booking['id']}", json={"check_out": "2027-01-09"}
    )
    assert response.status_code == 422


def test_patch_does_not_clash_with_itself(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    booking = make_booking(staff_client, guest_id)
    response = staff_client.patch(
        f"/bookings/{booking['id']}", json={"check_out": "2027-01-14"}
    )
    assert response.status_code == 200
    assert response.json()["nights"] == 4


def test_patch_into_another_booking_is_409(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    make_booking(staff_client, guest_id)
    other = make_booking(
        staff_client, guest_id, check_in="2027-02-01", check_out="2027-02-03"
    )
    response = staff_client.patch(
        f"/bookings/{other['id']}",
        json={"check_in": "2027-01-11", "check_out": "2027-01-12"},
    )
    assert response.status_code == 409


def test_soft_delete(staff_client: TestClient, admin_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    booking = make_booking(staff_client, guest_id)
    assert admin_client.delete(f"/bookings/{booking['id']}").status_code == 204
    assert staff_client.get(f"/bookings/{booking['id']}").status_code == 404
    assert staff_client.get("/bookings").json()["total"] == 0
    assert admin_client.delete(f"/bookings/{booking['id']}").status_code == 404


def test_list_pagination_and_filters(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    for day in range(1, 8):
        make_booking(
            staff_client,
            guest_id,
            room_number=100 + day,
            check_in=f"2027-03-{day:02d}",
            check_out=f"2027-03-{day + 1:02d}",
        )
    page1 = staff_client.get("/bookings?per_page=3").json()
    assert (page1["total"], page1["page"], len(page1["items"])) == (7, 1, 3)
    page3 = staff_client.get("/bookings?per_page=3&page=3").json()
    assert len(page3["items"]) == 1
    assert len(staff_client.get("/bookings?room_number=103").json()["items"]) == 1
    assert staff_client.get("/bookings?check_in_from=2027-03-05").json()["total"] == 3
    assert staff_client.get("/bookings?status=confirmed").json()["total"] == 0


@pytest.mark.parametrize(
    "query", ["page=0", "per_page=0", "per_page=101", "status=banana"]
)
def test_bad_list_params_are_422(staff_client: TestClient, query: str) -> None:
    assert staff_client.get(f"/bookings?{query}").status_code == 422


def test_list_dates_are_in_order(staff_client: TestClient) -> None:
    guest_id = make_guest(staff_client)
    make_booking(staff_client, guest_id, check_in="2027-05-10", check_out="2027-05-12")
    make_booking(
        staff_client,
        guest_id,
        room_number=300,
        check_in="2027-04-01",
        check_out="2027-04-02",
    )
    items = staff_client.get("/bookings").json()["items"]
    assert [i["check_in"] for i in items] == ["2027-04-01", "2027-05-10"]
