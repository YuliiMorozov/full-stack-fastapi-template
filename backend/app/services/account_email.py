import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta
from uuid import UUID

from fastapi import FastAPI
from sqlmodel import Session, col, select

from app.core.config import settings
from app.core.db import engine
from app.models import AccountEmail, User, get_datetime_utc
from app.utils import (
    generate_password_reset_token,
    generate_reset_password_email,
    send_email,
)

logger = logging.getLogger(__name__)


def deliver_account_email(*, now: datetime, user_id: UUID | None = None) -> bool:
    with Session(engine) as session:
        statement = (
            select(AccountEmail)
            .where(col(AccountEmail.next_attempt_at) <= now)
            .order_by(col(AccountEmail.next_attempt_at))
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if user_id is not None:
            statement = statement.where(AccountEmail.user_id == user_id)
        pending = session.exec(statement).first()
        if pending is None:
            return False

        user = session.get(User, pending.user_id)
        if user is None or user.email != pending.email:
            session.delete(pending)
        elif not user.is_active:
            pending.next_attempt_at = now + timedelta(minutes=5)
        else:
            try:
                token = generate_password_reset_token(user.email)
                email = generate_reset_password_email(user.email, user.email, token)
                delivered = send_email(
                    email_to=user.email,
                    subject=f"{settings.PROJECT_NAME} - Set up your account",
                    html_content=email.html_content,
                )
            except Exception:
                logger.warning("Account email delivery failed for user %s", user.id)
                delivered = False

            if delivered:
                session.delete(pending)
            else:
                pending.attempts += 1
                minutes = min(2 ** min(pending.attempts - 1, 6), 60)
                pending.next_attempt_at = now + timedelta(minutes=minutes)

        session.commit()
        return True


async def deliver_account_emails() -> None:
    while True:
        try:
            processed = await asyncio.to_thread(
                deliver_account_email, now=get_datetime_utc()
            )
        except Exception:
            logger.exception("Could not process account email queue")
            processed = False
        if not processed:
            await asyncio.sleep(5)


@asynccontextmanager
async def account_email_lifespan(_: FastAPI) -> AsyncIterator[None]:
    task = (
        asyncio.create_task(deliver_account_emails())
        if settings.emails_enabled
        else None
    )
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
