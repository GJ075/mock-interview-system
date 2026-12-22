from fastapi import APIRouter

from app.api import (
    admin_catalog,
    admin_content,
    admin_system,
    auth,
    evaluation,
    feedback,
    knowledge,
    me,
    positions,
    sessions,
    teacher,
    users,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(me.router)
api_router.include_router(users.router)
api_router.include_router(teacher.router)
api_router.include_router(sessions.router)
api_router.include_router(evaluation.router)
api_router.include_router(feedback.router)
api_router.include_router(positions.router)
api_router.include_router(knowledge.router)
api_router.include_router(admin_catalog.router)
api_router.include_router(admin_content.router)
api_router.include_router(admin_system.router)
