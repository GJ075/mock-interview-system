from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.interview import SessionDetailOut


class SkillNodeWeaknessOut(BaseModel):
    skill_node_id: int
    skill_node_name: str
    parent_id: int | None = None
    parent_name: str | None = None
    avg_score: float
    loss_rate: float
    turn_count: int
    question_count: int
    sessions: list[int] = Field(default_factory=list)
    # 样本量标注：该节点实际出现的已评轮次 / 场次数（可能小于诊断依据场次总数，
    # 如节点只在近 2 场中的 1 场出现 1 轮时 sample_turns=1、sample_sessions=1）。
    # 旧诊断 JSON 无此字段时默认 0，服务层会按 turn_count/sessions 兜底推导。
    sample_turns: int = 0
    sample_sessions: int = 0


class DimensionWeaknessOut(BaseModel):
    dimension: str
    group: str
    avg_score: float
    overall_mean: float
    gap: float
    below_mean: bool = True
    peer_avg: float | None = None
    sessions: list[int] = Field(default_factory=list)
    sample_sessions: int = 0


class DimensionAverageOut(BaseModel):
    dimension: str
    group: str
    avg_score: float
    peer_avg: float | None = None
    overall_mean: float
    gap: float
    below_mean: bool
    sample_sessions: int = 0


class DiagnosisOut(BaseModel):
    id: int
    position_id: int
    position_name: str
    position_code: str
    based_on_sessions: list[int] = Field(default_factory=list)
    weak_skill_nodes: list[SkillNodeWeaknessOut] = Field(default_factory=list)
    weak_dimensions: list[DimensionWeaknessOut] = Field(default_factory=list)
    dimension_averages: list[DimensionAverageOut] = Field(default_factory=list)
    generated_at: datetime
    note: str


class ResourceRecommendationOut(BaseModel):
    resource_id: int
    title: str
    type: str
    url: str | None = None
    content: str | None = None
    reason: str


class SkillNodeRecommendationOut(BaseModel):
    skill_node_id: int
    skill_node_name: str
    avg_score: float
    loss_rate: float
    turn_count: int
    sessions: list[int] = Field(default_factory=list)
    sample_turns: int = 0
    sample_sessions: int = 0
    resources: list[ResourceRecommendationOut] = Field(default_factory=list)


class RecommendationsOut(BaseModel):
    position_id: int
    position_name: str
    position_code: str
    based_on_sessions: list[int] = Field(default_factory=list)
    generated_at: datetime
    weak_skill_nodes: list[SkillNodeWeaknessOut] = Field(default_factory=list)
    weak_dimensions: list[DimensionWeaknessOut] = Field(default_factory=list)
    recommendations: list[SkillNodeRecommendationOut] = Field(default_factory=list)
    note: str


class PlanCreateRequest(BaseModel):
    position_id: int | None = Field(default=None, ge=1)
    # True 时删除该岗位已有练习计划并从生成日起重新排 7 天；False 时
    # 若已有覆盖今天的计划则直接返回该计划，不重复创建。
    regenerate: bool = False


class PlanTaskUpdateRequest(BaseModel):
    done: bool


class PlanTaskOut(BaseModel):
    id: int
    plan_id: int
    skill_node_id: int
    skill_node_name: str
    title: str
    resource_id: int | None = None
    resource_title: str | None = None
    resource_type: str | None = None
    due_date: date
    done_at: datetime | None = None
    done: bool
    is_overdue: bool
    overdue_days: int = 0


class PlanSummaryOut(BaseModel):
    total: int
    done_count: int
    remaining_count: int
    overdue_count: int
    progress_percent: float


class PlanOut(BaseModel):
    id: int
    user_id: int
    position_id: int
    position_name: str
    position_code: str
    week_start: date
    week_end: date
    created_at: datetime
    updated_at: datetime
    tasks: list[PlanTaskOut] = Field(default_factory=list)
    summary: PlanSummaryOut


class GrowthSessionOut(BaseModel):
    session_id: int
    mode: str
    difficulty: str
    total_score: float
    grade: str
    evaluated_at: datetime
    is_retest_of: int | None = None
    content: dict[str, float] = Field(default_factory=dict)
    expression: dict[str, float] = Field(default_factory=dict)
    content_score: float | None = None
    expression_score: float | None = None


class RadarSnapshotOut(BaseModel):
    session_id: int
    label: str
    total_score: float
    values: dict[str, float | None] = Field(default_factory=dict)


class GrowthRadarOut(BaseModel):
    labels: list[str] = Field(default_factory=list)
    active_dimensions: list[str] = Field(default_factory=list)
    first: RadarSnapshotOut | None = None
    latest: RadarSnapshotOut | None = None
    expression_available_both: bool = False


class GrowthOut(BaseModel):
    position_id: int
    position_name: str
    position_code: str
    series: list[GrowthSessionOut] = Field(default_factory=list)
    radar: GrowthRadarOut
    note: str


class RetestCreateRequest(BaseModel):
    pre_session_id: int = Field(ge=1)


class ParallelQuestionOut(BaseModel):
    pre_question_id: int
    pre_stem: str
    pre_skill_node_id: int | None = None
    pre_skill_node_name: str | None = None
    pre_category: str | None = None
    pre_difficulty: int | None = None
    post_question_id: int
    post_stem: str
    post_skill_node_id: int | None = None
    post_skill_node_name: str | None = None
    post_category: str | None = None
    post_difficulty: int | None = None
    match: str
    match_label: str


class RetestCreateOut(BaseModel):
    pre_session_id: int
    session: SessionDetailOut
    parallel_questions: list[ParallelQuestionOut] = Field(default_factory=list)


class ScoreComparisonOut(BaseModel):
    pre_score: float | None = None
    post_score: float | None = None
    delta: float | None = None
    improved: bool | None = None


class DimensionDeltaOut(BaseModel):
    dimension: str
    group: str
    pre_score: float | None = None
    post_score: float | None = None
    delta: float | None = None
    improved: bool | None = None


class RetestCompareOut(BaseModel):
    pre_session_id: int
    post_session_id: int
    position_id: int
    position_name: str
    mode: str
    difficulty: str
    question_count: int
    pre_total_score: float
    post_total_score: float
    pre_grade: str
    post_grade: str
    pre_evaluated_at: datetime | None = None
    post_evaluated_at: datetime | None = None
    total: ScoreComparisonOut
    content: ScoreComparisonOut
    expression: ScoreComparisonOut
    dimensions: list[DimensionDeltaOut] = Field(default_factory=list)
    parallel_questions: list[ParallelQuestionOut] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
