import pytest
from sqlmodel import Session

from app import crud, seed_demo
from app.core.config import settings
from app.models import UserCreate, UserRole
from tests.utils.utils import random_email, random_lower_string


def test_demo_seed_rolls_back_on_existing_email(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    available, existing = random_email(), random_email()
    user = crud.create_user(
        session=db,
        user_create=UserCreate(
            email=existing, password=random_lower_string(), is_active=False
        ),
    )
    original_hash = user.hashed_password
    monkeypatch.setattr(settings, "FASTAPI_ENV", "development")
    monkeypatch.setattr(
        seed_demo, "DEMO_USERS", {available: UserRole.manager, existing: UserRole.admin}
    )

    with pytest.raises(SystemExit, match="already exists"):
        seed_demo.seed()

    db.refresh(user)
    assert user.role == UserRole.member and not user.is_active
    assert user.hashed_password == original_hash
    assert crud.get_user_by_email(session=db, email=available) is None
