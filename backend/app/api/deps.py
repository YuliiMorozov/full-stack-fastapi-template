from collections.abc import Callable, Generator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session

from app.core import security
from app.core.config import settings
from app.core.db import engine
from app.models import TokenPayload, User, UserRole
from app.services.user_access import lock_user_access

reusable_oauth2 = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/login/access-token"
)


def get_db() -> Generator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(reusable_oauth2)]


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(session: SessionDep, token: TokenDep) -> User:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[security.ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        token_data = TokenPayload(**payload)
    except InvalidTokenError, ValidationError:
        raise unauthorized("Could not validate credentials")
    user = session.get(User, token_data.sub)
    if not user:
        raise unauthorized("User not found")
    if not user.is_active:
        raise unauthorized("Inactive user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole) -> Callable[[User], User]:
    def checker(current_user: CurrentUser) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=403, detail="The user doesn't have enough privileges"
            )
        return current_user

    return checker


require_admin = require_roles(UserRole.admin)
require_admin_or_manager = require_roles(UserRole.admin, UserRole.manager)


def lock_current_user(session: SessionDep, current_user: CurrentUser) -> User:
    user = lock_user_access(session, current_user.id)
    if user is None or not user.is_active:
        raise unauthorized("Inactive or deleted user")
    return user


LockedUser = Annotated[User, Depends(lock_current_user)]


def require_admin_for_write(current_user: LockedUser) -> User:
    return require_admin(current_user)


AdminWriteUser = Annotated[User, Depends(require_admin_for_write)]
