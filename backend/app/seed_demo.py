from secrets import token_urlsafe

from sqlmodel import Session

from app import crud
from app.core.config import settings
from app.core.db import engine
from app.models import UserCreate, UserRole

DEMO_USERS = {
    "admin@example.com": UserRole.admin,
    "manager@example.com": UserRole.manager,
    "member@example.com": UserRole.member,
}


def seed() -> None:
    if settings.FASTAPI_ENV != "development":
        raise SystemExit("Demo seed requires FASTAPI_ENV=development.")

    credentials = {}
    with Session(engine) as session:
        for email, role in DEMO_USERS.items():
            if crud.get_user_by_email(session=session, email=email) is not None:
                raise SystemExit(
                    f"{email} already exists. Use a clean review database."
                )
            password = token_urlsafe(18)
            crud.create_user(
                session=session,
                user_create=UserCreate(email=email, password=password, role=role),
                commit=False,
            )
            credentials[email] = password
        session.commit()

    for email, password in credentials.items():
        print(f"{DEMO_USERS[email].value}: {email}  {password}")  # noqa: T201


if __name__ == "__main__":
    seed()
