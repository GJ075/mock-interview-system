import io
from typing import Union

from fastapi import APIRouter, Depends, Path, Request, status
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import User
from app.db.session import get_db
from app.schemas.interview import (
    ASRCorrectionOut,
    ASRCorrectionRequest,
    AnswerOut,
    AnswerRequest,
    AudioDeleteOut,
    NextOut,
    ReplayOut,
    SessionCreateRequest,
    SessionDetailOut,
    VoiceAnswerOut,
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


@router.post("/{session_id}/answer", response_model=Union[AnswerOut, VoiceAnswerOut])
async def submit_answer(
    request: Request,
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Union[AnswerOut, VoiceAnswerOut]:
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()

    if content_type == "application/json":
        try:
            raw = await request.json()
        except Exception:
            raise AppError("VALIDATION_ERROR", "请求体 JSON 解析失败", 422) from None
        try:
            payload = AnswerRequest.model_validate(raw)
        except ValidationError:
            raise AppError("VALIDATION_ERROR", "请求参数校验失败", 422) from None
        return await interview_service.submit_answer(db, session_id, current_user, payload)

    if content_type == "multipart/form-data":
        form = await request.form()
        audio = form.get("audio")
        if audio is None or not hasattr(audio, "read"):
            raise AppError("AUDIO_REQUIRED", "请上传录音文件字段 audio", 400)
        consent_raw = str(form.get("consent_audio") or "").strip().lower()
        consent_audio = consent_raw in {"1", "true", "yes", "on"}
        audio_bytes = await audio.read()
        filename = getattr(audio, "filename", None) or "recording.webm"
        file_type = getattr(audio, "content_type", None) or "application/octet-stream"
        return await interview_service.submit_voice_answer(
            db,
            session_id,
            current_user,
            audio_bytes=audio_bytes,
            filename=filename,
            content_type=file_type,
            consent_audio=consent_audio,
        )

    raise AppError(
        "UNSUPPORTED_MEDIA_TYPE",
        "回答接口仅支持 application/json 或 multipart/form-data",
        415,
    )


@router.post("/{session_id}/answer/{turn_id}/correct-asr", response_model=ASRCorrectionOut)
async def correct_asr(
    payload: ASRCorrectionRequest,
    session_id: int = Path(ge=1),
    turn_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ASRCorrectionOut:
    return await interview_service.correct_asr(db, session_id, turn_id, current_user, payload)


@router.get("/{session_id}/turns/{turn_id}/audio")
async def get_turn_audio(
    session_id: int = Path(ge=1),
    turn_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    audio_bytes, media_type = await interview_service.get_turn_audio(
        db, session_id, turn_id, current_user
    )
    return StreamingResponse(
        io.BytesIO(audio_bytes),
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="turn-{turn_id}.audio"',
            "Cache-Control": "private, no-store",
        },
    )


@router.delete(
    "/{session_id}/turns/{turn_id}/audio", response_model=AudioDeleteOut
)
async def delete_turn_audio(
    session_id: int = Path(ge=1),
    turn_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AudioDeleteOut:
    return await interview_service.delete_turn_audio(
        db, session_id, turn_id, current_user
    )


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
