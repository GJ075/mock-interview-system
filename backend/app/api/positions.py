from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import (
    CompetencyModel,
    KnowledgeChunk,
    KnowledgeDoc,
    Position,
    Question,
    Resource,
    SkillNode,
    User,
    UserRole,
)
from app.db.session import get_db
from app.schemas.catalog import CompetencyOut, PositionOut, SkillTreeNode, SkillTreeOut
from app.schemas.positions import PositionOverviewOut

router = APIRouter(prefix="/positions", tags=["positions"])


def _get_visible_position(position: Position | None, current_user: User) -> Position:
    if position is None:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
    if not position.is_active and current_user.role != UserRole.admin.value:
        raise AppError("POSITION_NOT_FOUND", "岗位不存在", 404)
    return position


@router.get("", response_model=list[PositionOut])
async def list_positions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Position]:
    statement = select(Position).order_by(Position.id)
    if current_user.role != UserRole.admin.value:
        statement = statement.where(Position.is_active.is_(True))
    return list((await db.scalars(statement)).all())


@router.get("/overview", response_model=PositionOverviewOut)
async def positions_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PositionOverviewOut:
    position_filter = []
    if current_user.role != UserRole.admin.value:
        position_filter.append(Position.is_active.is_(True))

    position_ids = select(Position.id).where(*position_filter)

    async def count_rows(model, *conditions) -> int:
        value = await db.scalar(select(func.count()).select_from(model).where(*conditions))
        return int(value or 0)

    knowledge_chunks = await db.scalar(
        select(func.count(KnowledgeChunk.id))
        .join(KnowledgeDoc, KnowledgeChunk.doc_id == KnowledgeDoc.id)
        .where(KnowledgeDoc.position_id.in_(position_ids))
    )
    return PositionOverviewOut(
        positions=await count_rows(Position, *position_filter),
        skill_nodes=await count_rows(SkillNode, SkillNode.position_id.in_(position_ids)),
        questions=await count_rows(Question, Question.position_id.in_(position_ids)),
        knowledge_docs=await count_rows(
            KnowledgeDoc, KnowledgeDoc.position_id.in_(position_ids)
        ),
        knowledge_chunks=int(knowledge_chunks or 0),
        resources=await count_rows(
            Resource,
            Resource.skill_node_id.in_(
                select(SkillNode.id).where(SkillNode.position_id.in_(position_ids))
            ),
        ),
        competency_models=await count_rows(
            CompetencyModel, CompetencyModel.position_id.in_(position_ids)
        ),
    )


@router.get("/{position_id}/skill-tree", response_model=SkillTreeOut)
async def get_skill_tree(
    position_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillTreeOut:
    position = _get_visible_position(await db.get(Position, position_id), current_user)
    nodes = list(
        (
            await db.scalars(
                select(SkillNode)
                .where(SkillNode.position_id == position_id)
                .order_by(SkillNode.id)
            )
        ).all()
    )

    tree_nodes = {
        node.id: SkillTreeNode(
            id=node.id,
            name=node.name,
            weight=node.weight,
            parent_id=node.parent_id,
        )
        for node in nodes
    }
    roots: list[SkillTreeNode] = []
    for node in nodes:
        tree_node = tree_nodes[node.id]
        if node.parent_id is not None and node.parent_id in tree_nodes:
            tree_nodes[node.parent_id].children.append(tree_node)
        else:
            roots.append(tree_node)

    return SkillTreeOut(
        position_id=position.id,
        position_code=position.code,
        position_name=position.name,
        total_nodes=len(nodes),
        tree=roots,
    )


@router.get("/{position_id}/competency", response_model=list[CompetencyOut])
async def get_competency_model(
    position_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CompetencyModel]:
    _get_visible_position(await db.get(Position, position_id), current_user)
    return list(
        (
            await db.scalars(
                select(CompetencyModel)
                .where(CompetencyModel.position_id == position_id)
                .order_by(CompetencyModel.id)
            )
        ).all()
    )
