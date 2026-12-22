from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.db.models import User, UserRole
from app.db.session import get_db
from app.schemas.system import (
    AdminStatsOut,
    AuditLogListOut,
    ModelConfigOut,
    ModelConfigUpdateRequest,
)
from app.services import system_admin as system_admin_service

router = APIRouter(prefix="/admin", tags=["admin-system"])
admin_user = require_roles(UserRole.admin.value)


@router.get("/stats", response_model=AdminStatsOut)
async def get_admin_stats(
    current_user: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> AdminStatsOut:
    return await system_admin_service.get_stats(db)


@router.get("/model-config", response_model=ModelConfigOut)
async def get_model_config(
    current_user: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> ModelConfigOut:
    return await system_admin_service.get_model_configs(db)


@router.put("/model-config", response_model=ModelConfigOut)
async def update_model_config(
    payload: ModelConfigUpdateRequest,
    current_user: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> ModelConfigOut:
    return await system_admin_service.update_model_configs(db, current_user, payload)


@router.get("/audit-logs", response_model=AuditLogListOut)
async def get_audit_logs(
    action: str | None = Query(default=None, max_length=64),
    user_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> AuditLogListOut:
    return await system_admin_service.get_audit_logs(
        db, action=action, user_id=user_id, page=page, page_size=page_size
    )
