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


class TeacherCommonWeaknessOut(BaseModel):
    name: str
    count: int
    # diagnosis_skill_node：各学生最新诊断的短板技能节点；
    # report_weakness：各学生最新报告 weaknesses 文本。
    source: str
    avg_loss_rate: float | None = None


class TeacherWeakDimensionOut(BaseModel):
    dimension: str
    avg_score: float
    sample_count: int


class TeacherClassSummary(BaseModel):
    class_name: str
    student_count: int
    major_breakdown: dict[str, int]
    # 班级平均分：该班学生全部 reports.total_score 均值；无报告时为 None。
    average_score: float | None = None
    # 已评估人数：至少有一份报告的学生数（去重）。
    evaluated_student_count: int = 0
    evaluated_report_count: int = 0
    # 常见短板 top5（诊断短板节点 + 报告 weaknesses 聚合）；空数据为空列表。
    common_weaknesses: list[TeacherCommonWeaknessOut] = Field(default_factory=list)
    # 全班维度均分最低 3 维；空数据为空列表。
    weakest_dimensions: list[TeacherWeakDimensionOut] = Field(default_factory=list)


__all__ = [
    "UserRole",
    "UserOut",
    "SessionSummary",
    "SessionListOut",
    "TeacherClassSummary",
    "TeacherCommonWeaknessOut",
    "TeacherWeakDimensionOut",
]
