from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.deps import CurrentUser, DbDep
from app.models import User
from app.schemas import Token, UserCreate, UserOut
from app.security import DUMMY_HASH, create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(data: UserCreate, db: DbDep) -> UserOut:
    try:
        hashed = hash_password(data.password)
        user = User(
            full_name=data.full_name,
            email=data.email,
            hashed_password=hashed,
        )
        db.add(user)
        db.commit()
        return user
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A record with these details already exists or violates a constraint.",
        )


@router.post("/login")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: DbDep,
) -> Token:
    email = form.username.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    hashed = user.hashed_password if user is not None else DUMMY_HASH
    password_is_valid = verify_password(form.password, hashed)

    if user is None or not password_is_valid or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return Token(access_token=create_access_token(user.id))


@router.get("/me")
def get_me(user: CurrentUser) -> UserOut:
    return user
