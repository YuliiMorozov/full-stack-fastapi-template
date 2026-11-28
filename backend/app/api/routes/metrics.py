from fastapi import APIRouter, Depends
from sqlmodel import col, func, select

from app.api.deps import SessionDep, require_admin_or_manager
from app.models import MetricsPublic, User, UserRole

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get(
    "/",
    dependencies=[Depends(require_admin_or_manager)],
    response_model=MetricsPublic,
)
def read_metrics(session: SessionDep) -> MetricsPublic:
    rows = session.exec(
        select(
            User.role, func.count(), func.count().filter(col(User.is_active).is_(True))
        ).group_by(User.role)
    ).all()
    users_by_role = dict.fromkeys(UserRole, 0)
    for role, total, _ in rows:
        users_by_role[UserRole(role)] = total
    return MetricsPublic(
        total_users=sum(users_by_role.values()),
        active_users=sum(active for _, _, active in rows),
        users_by_role=users_by_role,
    )
