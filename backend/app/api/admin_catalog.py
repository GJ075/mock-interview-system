from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.errors import AppError
from app.db.models import CompetencyModel, Position, SkillNode, User, UserRole
from app.db.session import get_db
from app.schemas.catalog import (
    CompetencyCreate,
    CompetencyOut,
    CompetencyUpdate,
    PositionCreate,
    PositionOut,
    PositionUpdate,
    SkillNodeCreate,
    SkillNodeOut,
    SkillNodeUpdate,
)

router = APIRouter(prefix="/admin", tags=["admin-catalog"])
admin_user = require_roles(UserRole.admin.value)


async def _get_position(db: AsyncSession, position_id: int) -> Position:
    position = await db.get(Position, position_id)
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
    return position


async def _get_skill_node(db: AsyncSession, node_id: int) -> SkillNode:
    node = await db.get(SkillNode, node_id)
    if node is None:
        raise AppError("SKILL_NODE_NOT_FOUND", "技能节点不存在", 404)
    return node


async def _get_competency(db: AsyncSession, competency_id: int) -> CompetencyModel:
    competency = await db.get(CompetencyModel, competency_id)
    if competency is None:
        raise AppError("COMPETENCY_NOT_FOUND", "能力维度不存在", 404)
    return competency


async def _validate_parent(
    db: AsyncSession,
    position_id: int,
    parent_id: int | None,
    node_id: int | None = None,
) -> None:
    if parent_id is None:
        return
    parent = await db.get(SkillNode, parent_id)
    if parent is None or parent.position_id != position_id:
        raise AppError("PARENT_NOT_FOUND", "父技能节点不存在或不属于当前岗位", 422)
    if node_id is None:
        return
    if parent_id == node_id:
        raise AppError("INVALID_PARENT", "技能节点不能将自身设为父节点", 422)
    cursor: SkillNode | None = parent
    visited: set[int] = set()
    while cursor is not None and cursor.parent_id is not None:
        if cursor.id in visited:
            break
        visited.add(cursor.id)
        if cursor.parent_id == node_id:
            raise AppError("INVALID_PARENT", "不能将子节点设为父节点", 422)
        cursor = await db.get(SkillNode, cursor.parent_id)


@router.post("/positions", response_model=PositionOut, status_code=201)
async def create_position(
    payload: PositionCreate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Position:
    existing = await db.scalar(select(Position.id).where(Position.code == payload.code))
    if existing is not None:
        raise AppError("POSITION_CODE_TAKEN", "岗位编码已存在", 409)
    position = Position(**payload.model_dump())
    db.add(position)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppError("POSITION_CODE_TAKEN", "岗位编码已存在", 409) from None
    await db.refresh(position)
    return position


@router.put("/positions/{position_id}", response_model=PositionOut)
async def update_position(
    position_id: int,
    payload: PositionUpdate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Position:
    position = await _get_position(db, position_id)
    updates = payload.model_dump(exclude_unset=True)
    if "code" in updates and updates["code"] != position.code:
        existing = await db.scalar(
            select(Position.id).where(
                Position.code == updates["code"], Position.id != position_id
            )
        )
        if existing is not None:
            raise AppError("POSITION_CODE_TAKEN", "岗位编码已存在", 409)
    for field, value in updates.items():
        if value is not None:
            setattr(position, field, value)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppError("POSITION_CODE_TAKEN", "岗位编码已存在", 409) from None
    await db.refresh(position)
    return position


@router.delete("/positions/{position_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_position(
    position_id: int,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    position = await _get_position(db, position_id)
    await db.delete(position)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/positions/{position_id}/skill-nodes",
    response_model=SkillNodeOut,
    status_code=201,
)
async def create_skill_node(
    position_id: int,
    payload: SkillNodeCreate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> SkillNode:
    await _get_position(db, position_id)
    await _validate_parent(db, position_id, payload.parent_id)
    node = SkillNode(position_id=position_id, **payload.model_dump())
    db.add(node)
    await db.commit()
    await db.refresh(node)
    return node


@router.put("/skill-nodes/{node_id}", response_model=SkillNodeOut)
async def update_skill_node(
    node_id: int,
    payload: SkillNodeUpdate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> SkillNode:
    node = await _get_skill_node(db, node_id)
    updates = payload.model_dump(exclude_unset=True)
    if "parent_id" in updates:
        await _validate_parent(db, node.position_id, updates["parent_id"], node_id=node_id)
    for field, value in updates.items():
        if field == "parent_id" or value is not None:
            setattr(node, field, value)
    await db.commit()
    await db.refresh(node)
    return node


@router.delete("/skill-nodes/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill_node(
    node_id: int,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    node = await _get_skill_node(db, node_id)
    await db.delete(node)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/positions/{position_id}/competency",
    response_model=CompetencyOut,
    status_code=201,
)
async def create_competency(
    position_id: int,
    payload: CompetencyCreate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> CompetencyModel:
    await _get_position(db, position_id)
    existing = await db.scalar(
        select(CompetencyModel.id).where(
            CompetencyModel.position_id == position_id,
            CompetencyModel.dimension == payload.dimension,
        )
    )
    if existing is not None:
        raise AppError("COMPETENCY_TAKEN", "该能力维度已存在", 409)
    competency = CompetencyModel(position_id=position_id, **payload.model_dump())
    db.add(competency)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppError("COMPETENCY_TAKEN", "该能力维度已存在", 409) from None
    await db.refresh(competency)
    return competency


@router.put("/competency/{competency_id}", response_model=CompetencyOut)
async def update_competency(
    competency_id: int,
    payload: CompetencyUpdate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> CompetencyModel:
    competency = await _get_competency(db, competency_id)
    updates = payload.model_dump(exclude_unset=True)
    if "dimension" in updates and updates["dimension"] != competency.dimension:
        existing = await db.scalar(
            select(CompetencyModel.id).where(
                CompetencyModel.position_id == competency.position_id,
                func.lower(CompetencyModel.dimension) == updates["dimension"].lower(),
                CompetencyModel.id != competency_id,
            )
        )
        if existing is not None:
            raise AppError("COMPETENCY_TAKEN", "该能力维度已存在", 409)
    for field, value in updates.items():
        if value is not None:
            setattr(competency, field, value)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppError("COMPETENCY_TAKEN", "该能力维度已存在", 409) from None
    await db.refresh(competency)
    return competency


@router.delete("/competency/{competency_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_competency(
    competency_id: int,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    competency = await _get_competency(db, competency_id)
    await db.delete(competency)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
