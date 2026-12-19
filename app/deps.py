from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Booking, Guest

DbDep = Annotated[Session, Depends(get_db)]


def get_booking_or_404(booking_id: int, db: DbDep) -> Booking:
    """Route model binding. Soft-deleted bookings count as missing."""
    booking = db.get(Booking, booking_id)
    if booking is None or booking.deleted_at is not None:
        raise HTTPException(status_code=404, detail=f"Booking {booking_id} not found")
    return booking


def get_guest_or_404(guest_id: int, db: DbDep) -> Guest:
    guest = db.get(Guest, guest_id)
    if guest is None:
        raise HTTPException(status_code=404, detail=f"Guest {guest_id} not found")
    return guest


BookingDep = Annotated[Booking, Depends(get_booking_or_404)]
GuestDep = Annotated[Guest, Depends(get_guest_or_404)]
