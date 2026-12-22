from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.interview import DegradedEventOut


class EvaluationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    turn_id: int
    dimension: str
    score: float
    evidence: str
    retrieved_chunk_ids: list[int] = Field(default_factory=list)
    model_name: str
    prompt_version: str
    temperature: float


class TurnEvaluationOut(BaseModel):
    turn_id: int
    turn_index: int
    question_index: int
    is_followup: bool
    question_text: str
    answer_text: str
    duration_sec: int | None
    is_timeout: bool
    has_audio: bool
    speech_features: dict | None = None
    content_score: float
    expression_score: float | None = None
    evaluations: list[EvaluationOut] = Field(default_factory=list)


class ReportOut(BaseModel):
    id: int
    session_id: int
    position_id: int
    position_name: str
    position_code: str
    mode: str
    difficulty: str
    interviewer_style: str
    total_score: float
    grade: str
    dimension_scores: dict
    highlights: list[str]
    weaknesses: list[str]
    suggestions: list[str]
    feedback_generation_method: str = "template"
    feedback_model: str | None = None
    feedback_prompt_version: str | None = None
    feedback_degraded_reason: str | None = None
    peer_avg_snapshot: dict
    # 表达分依据：{voice_turns, total_turns, label}，无语音时表达维为 null 而非硬编码分
    expression_basis: dict = Field(default_factory=dict)
    created_at: datetime
    evaluated_at: datetime | None = None
    turns: list[TurnEvaluationOut] = Field(default_factory=list)
    degraded_events: list[DegradedEventOut] = Field(default_factory=list)
