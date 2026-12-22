from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.db.models import UserRole


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_no: str | None
    email: EmailStr
    name: str
    role: UserRole
    major: str | None
    grade: str | None
    class_name: str | None
    skill_tags: list[str]
    target_position_id: int | None
    created_at: datetime
    updated_at: datetime


class SessionSummary(BaseModel):
    id: int
    position_id: int
    position_name: str
    position_code: str
    mode: str
    difficulty: str | None
    question_count: int
    duration_limit: int
    status: str
    current_question_index: int
    total_turns: int = 0
    started_at: datetime | None
    finished_at: datetime | None
    is_retest_of: int | None


class SessionListOut(BaseModel):
    items: list[SessionSummary] = Field(default_factory=list)
    total: int = 0


class TeacherClassSummary(BaseModel):
    class_name: str
    student_count: int
    major_breakdown: dict[str, int]


__all__ = ["UserRole", "UserOut", "SessionSummary", "SessionListOut", "TeacherClassSummary"]
