from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["system"])


@router.get("/health")
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "mock-interview-api",
        "version": settings.app_version,
        "environment": settings.app_env,
    }
