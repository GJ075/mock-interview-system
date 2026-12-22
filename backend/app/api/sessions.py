from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.schemas.interview import (
    AnswerOut,
    AnswerRequest,
    NextOut,
    ReplayOut,
    SessionCreateRequest,
    SessionDetailOut,
)
from app.services import interview as interview_service

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionDetailOut, status_code=status.HTTP_201_CREATED)
async def create_session(
    payload: SessionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailOut:
    return await interview_service.create_session(db, current_user, payload)


@router.get("/{session_id}", response_model=SessionDetailOut)
async def get_session(
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailOut:
    return await interview_service.get_session_detail(db, session_id, current_user)


@router.post("/{session_id}/answer", response_model=AnswerOut)
async def submit_answer(
    payload: AnswerRequest,
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AnswerOut:
    return await interview_service.submit_answer(db, session_id, current_user, payload)


@router.post("/{session_id}/next", response_model=NextOut)
async def next_step(
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NextOut:
    return await interview_service.process_next(db, session_id, current_user)


@router.post("/{session_id}/finish", response_model=SessionDetailOut)
async def finish_session(
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailOut:
    return await interview_service.finish_session(db, session_id, current_user)


@router.get("/{session_id}/replay", response_model=ReplayOut)
async def get_session_replay(
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReplayOut:
    return await interview_service.get_replay(db, session_id, current_user)
