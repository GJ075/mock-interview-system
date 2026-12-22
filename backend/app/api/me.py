from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import UpdateMeRequest
from app.schemas.common import SessionListOut, UserOut
from app.schemas.system import DeleteMyDataOut
from app.services import system_admin as system_admin_service
from app.services.interview import list_user_sessions

router = APIRouter(tags=["me"])


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.put("/me", response_model=UserOut)
async def update_me(
    payload: UpdateMeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    updates = payload.model_dump(exclude_unset=True)

    if "name" in updates and updates["name"] is None:
        raise AppError("VALIDATION_ERROR", "姓名不能为空", 422)
    if "class_name" in updates and current_user.role == "teacher":
        if updates["class_name"] != current_user.class_name:
            raise AppError("FORBIDDEN", "教师班级由管理员分配，不可自行修改", 403)
    if "skill_tags" in updates and updates["skill_tags"] is None:
        updates["skill_tags"] = []

    for field, value in updates.items():
        setattr(current_user, field, value)

    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.get("/me/sessions", response_model=SessionListOut)
async def get_my_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SessionListOut:
    return await list_user_sessions(db, current_user)


@router.delete("/me/data", response_model=DeleteMyDataOut)
async def delete_my_data(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeleteMyDataOut:
    return await system_admin_service.delete_my_data(db, current_user)
