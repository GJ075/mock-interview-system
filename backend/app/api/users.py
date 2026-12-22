from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import User, UserRole
from app.db.session import get_db
from app.schemas.common import UserOut

router = APIRouter(tags=["users"])


@router.get("/users/{user_id}", response_model=UserOut)
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    if current_user.role != UserRole.admin.value and current_user.id != user_id:
        raise AppError("FORBIDDEN", "无权查看其他用户资料", 403)

    user = await db.get(User, user_id)
    if user is None:
        raise AppError("USER_NOT_FOUND", "用户不存在", 404)
    return user
