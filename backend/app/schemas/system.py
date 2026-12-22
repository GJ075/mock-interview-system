from datetime import datetime

from pydantic import BaseModel, Field


class ModelConfigItemOut(BaseModel):
    id: int
    provider: str
    model_name: str
    base_url: str
    quota: int | None = None
    degrade_policy: dict = Field(default_factory=dict)
    is_active: bool
    key_source: str = ".env（只读）"
    api_key_configured: bool
    key_note: str
    runtime: dict = Field(default_factory=dict)
    updated_at: datetime


class ModelConfigOut(BaseModel):
    items: list[ModelConfigItemOut] = Field(default_factory=list)
    note: str


class ModelConfigItemUpdate(BaseModel):
    provider: str = Field(min_length=1, max_length=32)
    model_name: str | None = Field(default=None, min_length=1, max_length=128)
    base_url: str | None = Field(default=None, max_length=500)
    quota: int | None = Field(default=None, ge=0)
    degrade_policy: dict | None = None
    is_active: bool | None = None


class ModelConfigUpdateRequest(BaseModel):
    items: list[ModelConfigItemUpdate] = Field(min_length=1, max_length=10)


class UserStatsOut(BaseModel):
    total: int
    students: int
    teachers: int
    admins: int


class SessionStatsOut(BaseModel):
    total: int
    by_status: dict[str, int] = Field(default_factory=dict)
    by_mode: dict[str, int] = Field(default_factory=dict)
    by_difficulty: dict[str, int] = Field(default_factory=dict)


class ReportStatsOut(BaseModel):
    count: int
    avg_total_score: float | None = None
    avg_content_score: float | None = None
    avg_expression_score: float | None = None
    grade_distribution: dict[str, int] = Field(default_factory=dict)


class PositionStatsOut(BaseModel):
    position_id: int
    name: str
    code: str
    session_count: int
    evaluated_count: int
    report_count: int
    avg_total_score: float | None = None
    avg_content_score: float | None = None


class CommonWeaknessNodeOut(BaseModel):
    skill_node_id: int
    skill_node_name: str
    count: int
    avg_loss_rate: float


class CommonWeaknessDimensionOut(BaseModel):
    dimension: str
    count: int
    avg_score: float


class FeedbackStatsOut(BaseModel):
    diagnosis_count: int
    plan_count: int
    task_total: int
    task_done: int
    retest_count: int


class KnowledgeStatsOut(BaseModel):
    questions: int
    knowledge_docs: int
    knowledge_chunks: int
    resources: int


class AdminStatsOut(BaseModel):
    users: UserStatsOut
    positions: list[PositionStatsOut] = Field(default_factory=list)
    sessions: SessionStatsOut
    reports: ReportStatsOut
    feedback: FeedbackStatsOut
    knowledge: KnowledgeStatsOut
    common_weaknesses: dict = Field(default_factory=dict)
    generated_at: datetime


class AuditLogOut(BaseModel):
    id: int
    user_id: int | None = None
    actor_name: str | None = None
    actor_email: str | None = None
    actor_role: str | None = None
    action: str
    detail: dict = Field(default_factory=dict)
    created_at: datetime


class AuditLogListOut(BaseModel):
    items: list[AuditLogOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    pages: int
    available_actions: list[str] = Field(default_factory=list)


class DeleteMyDataOut(BaseModel):
    deleted: dict[str, int] = Field(default_factory=dict)
    retained_audit_logs: bool = True
    message: str
