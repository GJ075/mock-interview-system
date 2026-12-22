from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.models import User
from app.db.session import get_db
from app.schemas.evaluation import ReportOut
from app.services import evaluation as evaluation_service
from app.services.report_export import render_markdown, render_pdf

router = APIRouter(prefix="/sessions", tags=["evaluation"])


@router.post("/{session_id}/evaluate", response_model=ReportOut)
async def evaluate_session(
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReportOut:
    return await evaluation_service.evaluate_session(db, session_id, current_user)


@router.post("/{session_id}/reevaluate", response_model=ReportOut)
async def reevaluate_session(
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReportOut:
    return await evaluation_service.reevaluate_session(db, session_id, current_user)


@router.get("/{session_id}/report", response_model=ReportOut)
async def get_session_report(
    session_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReportOut:
    return await evaluation_service.get_report(db, session_id, current_user)


@router.get("/{session_id}/report/export")
async def export_session_report(
    session_id: int = Path(ge=1),
    format: str = Query(default="markdown", description="导出格式：markdown 或 pdf"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    normalized = format.strip().lower()
    if normalized in {"md", "markdown"}:
        normalized = "markdown"
    if normalized not in {"markdown", "pdf"}:
        raise AppError("UNSUPPORTED_EXPORT_FORMAT", "导出格式仅支持 markdown 或 pdf", 400)
    report = await evaluation_service.get_report(db, session_id, current_user)
    if normalized == "markdown":
        content = render_markdown(report).encode("utf-8")
        return Response(
            content=content,
            media_type="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="report-{session_id}.md"',
                "Cache-Control": "private, no-store",
            },
        )
    content = render_pdf(report)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="report-{session_id}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )
