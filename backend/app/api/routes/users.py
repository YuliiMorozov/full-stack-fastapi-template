import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from app import crud
from app.api.deps import (
    AdminWriteUser,
    CurrentUser,
    LockedUser,
    SessionDep,
    require_admin_for_write,
    require_admin_or_manager,
)
from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.models import (
    AccountEmail,
    AdminUserUpdate,
    Message,
    UpdatePassword,
    User,
    UserCreate,
    UserPublic,
    UserRegister,
    UserRole,
    UsersPublic,
    UserUpdateMe,
)

router = APIRouter(prefix="/users", tags=["users"])


@contextmanager
def handle_duplicate_email(
    session: Session,
    *,
    status_code: int = 409,
    detail: str = "User with this email already exists",
) -> Iterator[None]:
    try:
        yield
    except IntegrityError as exc:
        session.rollback()
        if (
            isinstance(exc.orig, UniqueViolation)
            and exc.orig.diag.constraint_name == "ix_user_email"
        ):
            raise HTTPException(
                status_code=status_code,
                detail=detail,
            ) from exc
        raise


@router.get(
    "/",
    dependencies=[Depends(require_admin_or_manager)],
    response_model=UsersPublic,
)
def read_users(
    session: SessionDep,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> UsersPublic:
    count = session.exec(select(func.count()).select_from(User)).one()
    statement = (
        select(User)
        .order_by(col(User.created_at).desc().nulls_last(), col(User.id).desc())
        .offset(skip)
        .limit(limit)
    )
    users = session.exec(statement).all()
    return UsersPublic(
        data=[UserPublic.model_validate(user) for user in users], count=count
    )


@router.post(
    "/", dependencies=[Depends(require_admin_for_write)], response_model=UserPublic
)
def create_user(*, session: SessionDep, user_in: UserCreate) -> User:
    with handle_duplicate_email(
        session,
        status_code=400,
        detail="The user with this email already exists in the system.",
    ):
        user = crud.create_user(session=session, user_create=user_in, commit=False)
        if settings.emails_enabled:
            session.add(AccountEmail(user_id=user.id, email=user.email))
        session.commit()
    session.refresh(user)
    return user


@router.patch("/me", response_model=UserPublic)
def update_user_me(
    *, session: SessionDep, user_in: UserUpdateMe, current_user: CurrentUser
) -> User:
    with handle_duplicate_email(session):
        current_user.sqlmodel_update(user_in.model_dump(exclude_unset=True))
        session.commit()
    session.refresh(current_user)
    return current_user


@router.patch("/me/password", response_model=Message)
def update_password_me(
    *, session: SessionDep, body: UpdatePassword, current_user: CurrentUser
) -> Message:
    verified, _ = verify_password(body.current_password, current_user.hashed_password)
    if not verified:
        raise HTTPException(status_code=400, detail="Incorrect password")
    if body.current_password == body.new_password:
        raise HTTPException(
            status_code=400, detail="New password cannot be the same as the current one"
        )
    hashed_password = get_password_hash(body.new_password)
    current_user.hashed_password = hashed_password
    session.add(current_user)
    session.commit()
    return Message(message="Password updated successfully")


@router.get("/me", response_model=UserPublic)
def read_user_me(current_user: CurrentUser, response: Response) -> User:
    response.headers["Cache-Control"] = "no-store"
    return current_user


@router.delete("/me", response_model=Message)
def delete_user_me(session: SessionDep, current_user: LockedUser) -> Message:
    if current_user.role == UserRole.admin:
        raise HTTPException(
            status_code=403, detail="Admins are not allowed to delete themselves"
        )
    session.delete(current_user)
    session.commit()
    return Message(message="User deleted successfully")


@router.post("/signup", response_model=UserPublic)
def register_user(session: SessionDep, user_in: UserRegister) -> User:
    detail = "The user with this email already exists in the system"
    if crud.get_user_by_email(session=session, email=user_in.email):
        raise HTTPException(status_code=400, detail=detail)
    with handle_duplicate_email(session, status_code=400, detail=detail):
        return crud.create_user(
            session=session, user_create=UserCreate.model_validate(user_in)
        )


@router.get("/{user_id}", response_model=UserPublic)
def read_user_by_id(
    user_id: uuid.UUID, session: SessionDep, current_user: CurrentUser
) -> User:
    if user_id == current_user.id:
        return current_user
    require_admin_or_manager(current_user)
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch("/{user_id}", response_model=UserPublic)
def update_user(
    *,
    session: SessionDep,
    current_user: AdminWriteUser,
    user_id: uuid.UUID,
    user_in: AdminUserUpdate,
) -> User:
    if user_id == current_user.id and (
        (user_in.role is not None and user_in.role != UserRole.admin)
        or user_in.is_active is False
    ):
        raise HTTPException(
            status_code=403, detail="Admins cannot remove their own access"
        )

    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=404, detail="The user with this id does not exist in the system"
        )

    expected = user_in.expected_access
    if expected is not None and (
        (user_in.role is not None and expected.role != user.role)
        or (user_in.is_active is not None and expected.is_active != user.is_active)
    ):
        raise HTTPException(
            status_code=409, detail="User access changed. Reload and try again."
        )

    with handle_duplicate_email(session):
        return crud.update_user(session=session, db_user=user, user_in=user_in)


@router.delete("/{user_id}")
def delete_user(
    session: SessionDep, current_user: AdminWriteUser, user_id: uuid.UUID
) -> Message:
    if user_id == current_user.id:
        raise HTTPException(
            status_code=403, detail="Admins are not allowed to delete themselves"
        )
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    session.delete(user)
    session.commit()
    return Message(message="User deleted successfully")
