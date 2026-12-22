from fastapi import APIRouter, Depends, Path

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import User, UserRole

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("/{session_id}/replay")
async def get_session_replay(
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
) -> dict:
    # 阶段 1 先落音频访问隔离；回放数据在阶段 3 接入面试会话后填充。
    if current_user.role == UserRole.teacher.value:
        raise AppError("AUDIO_ACCESS_FORBIDDEN", "教师无权访问学生个人音频记录", 403)
    raise AppError("SESSION_NOT_FOUND", "面试记录不存在", 404)
