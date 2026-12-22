from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.errors import AppError
from app.db.models import User, UserRole
from app.db.session import get_db
from app.schemas.common import TeacherClassSummary

router = APIRouter(prefix="/teacher", tags=["teacher"])


@router.get("/class-summary", response_model=TeacherClassSummary)
async def get_class_summary(
    current_user: User = Depends(require_roles(UserRole.teacher.value)),
    db: AsyncSession = Depends(get_db),
) -> TeacherClassSummary:
    if not current_user.class_name:
        raise AppError("CLASS_NOT_ASSIGNED", "教师账号未绑定班级", 400)

    rows = (
        await db.execute(
            select(User.major, func.count(User.id))
            .where(
                User.role == UserRole.student.value,
                User.class_name == current_user.class_name,
            )
            .group_by(User.major)
        )
    ).all()

    major_breakdown = {
        (major or "未填写"): int(count) for major, count in rows
    }
    return TeacherClassSummary(
        class_name=current_user.class_name,
        student_count=sum(major_breakdown.values()),
        major_breakdown=dict(sorted(major_breakdown.items())),
    )
