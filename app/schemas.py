from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

BookingStatus = Literal["pending", "confirmed", "cancelled"]


class GuestCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    phone: str | None = Field(default=None, max_length=30)


class GuestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    phone: str | None


class BookingCreate(BaseModel):
    guest_id: int = Field(gt=0)
    room_number: int = Field(gt=0)
    check_in: date
    check_out: date
    nightly_rate: Decimal = Field(gt=0, max_digits=8, decimal_places=2)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def check_dates(self) -> BookingCreate:
        if self.check_out <= self.check_in:
            raise ValueError("check_out must be after check_in")
        return self


class BookingUpdate(BaseModel):
    """Every field is optional: this is for PATCH."""

    room_number: int | None = Field(default=None, gt=0)
    check_in: date | None = None
    check_out: date | None = None
    nightly_rate: Decimal | None = Field(
        default=None, gt=0, max_digits=8, decimal_places=2
    )
    status: BookingStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    guest_id: int
    created_by_id: int | None
    room_number: int
    check_in: date
    check_out: date
    nights: int
    status: BookingStatus
    nightly_rate: float
    total_price: float
    notes: str | None
    created_at: datetime
    updated_at: datetime


class Page[T](BaseModel):
    """The list envelope: like a Laravel paginated resource."""

    items: list[T]
    total: int
    page: int
    per_page: int


class UserCreate(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    full_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=128)

    @field_validator(
        "email", mode="before"
    )  # "before" = clean it, then check the pattern
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class UserOut(BaseModel):
    """No hashed_password here: like $hidden in Laravel."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
