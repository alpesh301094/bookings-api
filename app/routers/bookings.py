from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.deps import AdminUser, BookingDep, CurrentUser, DbDep
from app.models import Booking, Guest
from app.schemas import BookingCreate, BookingOut, BookingStatus, BookingUpdate, Page

router = APIRouter(prefix="/bookings", tags=["bookings"])
GUEST_EDITABLE = {"check_in", "check_out", "notes", "status"}


def active_bookings():
    """Like a Laravel global scope: hide soft-deleted rows."""
    return select(Booking).where(Booking.deleted_at.is_(None))


def has_overlap(
    db: Session,
    room: int,
    check_in: date,
    check_out: date,
    exclude_id: int | None = None,
) -> bool:
    """Is the room already booked in these dates? Cancelled bookings do not count."""
    stmt = (
        select(func.count())
        .select_from(Booking)
        .where(
            Booking.room_number == room,
            Booking.deleted_at.is_(None),
            Booking.status != "cancelled",
            Booking.check_in < check_out,
            Booking.check_out > check_in,
        )
    )
    if exclude_id is not None:
        stmt = stmt.where(Booking.id != exclude_id)
    return db.scalar(stmt) > 0


@router.post("", status_code=201)
def create_booking(user: CurrentUser, data: BookingCreate, db: DbDep) -> BookingOut:
    if db.get(Guest, data.guest_id) is None:
        raise HTTPException(status_code=404, detail=f"Guest {data.guest_id} not found")
    if has_overlap(db, data.room_number, data.check_in, data.check_out):
        raise HTTPException(
            status_code=409, detail="Room is already booked for these dates"
        )
    booking = Booking(**data.model_dump())
    booking.created_by_id = user.id
    db.add(booking)
    db.commit()
    return booking


@router.get("")
def list_bookings(
    user: CurrentUser,
    db: DbDep,
    status: BookingStatus | None = None,
    room_number: Annotated[int | None, Query(gt=0)] = None,
    guest_id: Annotated[int | None, Query(gt=0)] = None,
    check_in_from: date | None = None,
    check_in_to: date | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 10,
) -> Page[BookingOut]:
    """List bookings with filters and pagination."""
    stmt = active_bookings()
    if user.role == "guest":
        stmt = stmt.where(Booking.created_by_id == user.id)
    if status is not None:
        stmt = stmt.where(Booking.status == status)
    if room_number is not None:
        stmt = stmt.where(Booking.room_number == room_number)
    if guest_id is not None:
        stmt = stmt.where(Booking.guest_id == guest_id)
    if check_in_from is not None:
        stmt = stmt.where(Booking.check_in >= check_in_from)
    if check_in_to is not None:
        stmt = stmt.where(Booking.check_in <= check_in_to)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(
        stmt.order_by(Booking.check_in, Booking.id)
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).all()
    return Page[BookingOut](items=rows, total=total, page=page, per_page=per_page)


@router.get("/{booking_id}")
def get_bookings(booking: BookingDep) -> BookingOut:
    return booking


@router.patch("/{booking_id}", status_code=200)
def update_booking(
    user: CurrentUser,
    data: BookingUpdate,
    booking: BookingDep,
    db: DbDep,
) -> BookingOut:
    changes = data.model_dump(exclude_unset=True)

    if user.role == "guest":
        forbidden = set(changes) - GUEST_EDITABLE
        if forbidden or changes.get("status", "cancelled") != "cancelled":
            raise HTTPException(
                status_code=403,
                detail="Guests can only change dates and notes, or cancel",
            )

    new_in = changes.get("check_in", booking.check_in)
    new_out = changes.get("check_out", booking.check_out)
    if new_out <= new_in:
        raise HTTPException(
            status_code=422,
            detail="check_out must be after check_in",
        )

    new_status = changes.get("status", booking.status)
    room = changes.get("room_number", booking.room_number)
    if new_status != "cancelled" and has_overlap(
        db,
        room,
        new_in,
        new_out,
        booking.id,
    ):
        raise HTTPException(
            status_code=409,
            detail="Room is already booked for these dates",
        )

    for field, value in changes.items():
        setattr(booking, field, value)

    db.commit()
    return booking


@router.delete("/{booking_id}", status_code=204)
def delete_booking(user: AdminUser, booking: BookingDep, db: DbDep) -> Response:
    booking.deleted_at = func.now()
    db.commit()
    return Response(status_code=204)
