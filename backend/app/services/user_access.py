import uuid

from sqlalchemy import text
from sqlmodel import Session

from app.models import User

# Cross-user access updates need a shared lock.
ACCESS_WRITE_LOCK = 0x524F4C45


def lock_user_access(session: Session, user_id: uuid.UUID) -> User | None:
    session.execute(
        text("SELECT pg_advisory_xact_lock(:key)"), {"key": ACCESS_WRITE_LOCK}
    )
    return session.get(User, user_id, populate_existing=True)
