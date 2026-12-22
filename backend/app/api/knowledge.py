from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.schemas.catalog import KnowledgeSearchOut, KnowledgeSearchRequest
from app.services.knowledge import search_knowledge

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/search", response_model=KnowledgeSearchOut)
async def search_knowledge_base(
    payload: KnowledgeSearchRequest,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KnowledgeSearchOut:
    result = await search_knowledge(
        db,
        position_id=payload.position_id,
        query=payload.query,
        top_k=payload.top_k,
    )
    return KnowledgeSearchOut(**result)
