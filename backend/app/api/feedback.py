from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.schemas.feedback import (
    DiagnosisOut,
    GrowthOut,
    PlanCreateRequest,
    PlanOut,
    PlanTaskOut,
    PlanTaskUpdateRequest,
    RecommendationsOut,
    RetestCompareOut,
    RetestCreateOut,
    RetestCreateRequest,
)
from app.services import feedback as feedback_service

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.get("/diagnosis", response_model=DiagnosisOut)
async def get_diagnosis(
    position_id: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DiagnosisOut:
    return await feedback_service.get_diagnosis(db, current_user, position_id)


@router.get("/recommendations", response_model=RecommendationsOut)
async def get_recommendations(
    position_id: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RecommendationsOut:
    return await feedback_service.get_recommendations(db, current_user, position_id)


@router.get("/plan", response_model=PlanOut)
async def get_plan(
    position_id: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlanOut:
    return await feedback_service.get_plan(db, current_user, position_id)


@router.post("/plan", response_model=PlanOut)
async def create_plan(
    payload: PlanCreateRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlanOut:
    position_id = payload.position_id if payload is not None else None
    regenerate = payload.regenerate if payload is not None else False
    return await feedback_service.create_plan(
        db, current_user, position_id, regenerate=regenerate
    )


@router.patch("/plan/tasks/{task_id}", response_model=PlanTaskOut)
async def update_plan_task(
    payload: PlanTaskUpdateRequest,
    task_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlanTaskOut:
    return await feedback_service.update_plan_task(db, current_user, task_id, payload.done)


@router.get("/growth", response_model=GrowthOut)
async def get_growth(
    position_id: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GrowthOut:
    return await feedback_service.get_growth(db, current_user, position_id)


@router.post("/retest", response_model=RetestCreateOut)
async def create_retest(
    payload: RetestCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RetestCreateOut:
    return await feedback_service.create_retest(db, current_user, payload.pre_session_id)


@router.get("/retest/compare", response_model=RetestCompareOut)
async def compare_retest(
    pre: int = Query(ge=1),
    post: int = Query(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RetestCompareOut:
    return await feedback_service.compare_retest(db, current_user, pre, post)
