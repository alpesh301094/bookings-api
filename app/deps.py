from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Booking, Guest, User
from app.security import decode_access_token

DbDep = Annotated[Session, Depends(get_db)]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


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


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: DbDep) -> User:
    """Read the token from the Authorization header and load the user."""
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    user_id = decode_access_token(token)
    if user_id is None:
        raise unauthorized
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


BookingDep = Annotated[Booking, Depends(get_booking_or_404)]
GuestDep = Annotated[Guest, Depends(get_guest_or_404)]
CurrentUser = Annotated[User, Depends(get_current_user)]
