from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.deps import CurrentUser, DbDep, GuestDep, StaffUser
from app.models import Guest
from app.schemas import GuestCreate, GuestOut

router = APIRouter(prefix="/guests", tags=["guests"])


def check_email_exists(db: Session, email: str) -> bool:
    stmt = select(Guest).where(Guest.email == email)
    user = db.execute(stmt).scalar_one_or_none()
    return user is not None


@router.post("", status_code=201)
def create_guest(user: CurrentUser, data: GuestCreate, db: DbDep) -> GuestOut:
    try:
        guest = Guest(**data.model_dump())
        db.add(guest)
        db.commit()
        return guest
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A record with these details already exists or violates a constraint.",
        )


@router.get("/{guest_id}", status_code=200)
def get_guest(user: StaffUser, guest: GuestDep) -> GuestOut:
    return guest


@router.get("", response_model=list[GuestOut])
def get_all_items(user: CurrentUser, db: DbDep):
    items = db.scalars(select(Guest)).all()
    return items
