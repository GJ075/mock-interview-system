from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Difficulty = Literal["easy", "medium", "hard"]
InterviewerStyle = Literal["温和", "严格", "专业"]
SessionMode = Literal["text", "voice"]
DecisionAction = Literal["followup", "next", "finish"]


class SessionCreateRequest(BaseModel):
    position_id: int = Field(ge=1)
    difficulty: Difficulty = "medium"
    question_count: int = Field(default=6, ge=1, le=12)
    duration_limit: int | None = Field(default=None, ge=30, le=7200)
    interviewer_style: InterviewerStyle = "专业"
    mode: SessionMode = "text"


class DegradedEventOut(BaseModel):
    stage: str
    reason: str
    message: str


class CurrentTurnOut(BaseModel):
    id: int
    turn_index: int
    question_index: int
    is_followup: bool
    followup_number: int = 0
    question_text: str
    question_id: int | None
    category: str
    difficulty: int
    status: str
    asked_at: datetime
    per_question_limit_sec: int
    question_elapsed_seconds: int
    question_remaining_seconds: int
    is_over_question_limit: bool
    answer_text: str | None = None
    asr_raw_text: str | None = None
    asr_confidence: float | None = None
    speech_features: dict | None = None
    has_audio: bool = False


class SessionDetailOut(BaseModel):
    id: int
    user_id: int
    position_id: int
    position_code: str
    position_name: str
    mode: str
    difficulty: str
    question_count: int
    duration_limit: int
    interviewer_style: str
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    is_retest_of: int | None
    current_question_index: int
    total_questions: int
    opening_text: str | None
    elapsed_seconds: int
    remaining_seconds: int
    session_timed_out: bool
    completed_main_questions: int
    followup_count: int
    degraded_events: list[DegradedEventOut] = Field(default_factory=list)
    current_turn: CurrentTurnOut | None = None
    # 组卷配比明示：实际题量、目标比例（tech/project/scenario/behavior=40/30/20/10）、
    # 实际占比与目标的偏差（百分点）及一句话说明，题库不足导致偏离时不静默。
    category_counts: dict[str, int] = Field(default_factory=dict)
    category_target_ratios: dict[str, float] = Field(default_factory=dict)
    ratio_deviation: dict[str, float] = Field(default_factory=dict)
    ratio_deviation_note: str = ""


class AnswerRequest(BaseModel):
    answer_text: str = Field(min_length=1, max_length=5000)

    @field_validator("answer_text")
    @classmethod
    def strip_answer(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("回答内容不能为空")
        return stripped


class AnswerOut(BaseModel):
    turn_id: int
    status: str
    duration_sec: int
    is_timeout: bool
    per_question_limit_sec: int
    session_timed_out: bool
    message: str


class VoiceAnswerOut(BaseModel):
    turn_id: int
    status: Literal["transcribed", "text_fallback"]
    asr_status: Literal["ok", "degraded"]
    asr_raw_text: str | None = None
    asr_confidence: float | None = None
    answer_text: str | None = None
    speech_features: dict | None = None
    duration_sec: float | None = None
    consent_audio: bool
    degraded: bool = False
    fallback_mode: str | None = None
    message: str
    degraded_event: DegradedEventOut | None = None


class ASRCorrectionRequest(BaseModel):
    answer_text: str = Field(min_length=1, max_length=5000)
    confirm: bool = True

    @field_validator("answer_text")
    @classmethod
    def strip_answer(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("转写文本不能为空")
        return stripped


class ASRCorrectionOut(BaseModel):
    turn_id: int
    status: str
    answer_text: str
    asr_raw_text: str | None
    speech_features: dict
    was_corrected: bool
    confirmed: bool


class DecisionOut(BaseModel):
    action: DecisionAction
    reason: str
    coverage: int | None = None
    hit_points: list[str] = Field(default_factory=list)
    miss_points: list[str] = Field(default_factory=list)
    deep_keyword: bool = False
    retrieved_chunk_ids: list[int] = Field(default_factory=list)
    source: str
    # 追问决策来源：llm（LLM should_followup 生效）/ fallback_rule / rule_cap 等
    decision_source: str = ""
    followup_count: int = 0
    question_index: int = 0


class NextOut(BaseModel):
    decision: DecisionOut
    session: SessionDetailOut


class ReplayEvaluationOut(BaseModel):
    dimension: str
    score: float
    evidence: str


class AudioDeleteOut(BaseModel):
    deleted: bool


class ReplayTurnOut(BaseModel):
    id: int
    turn_index: int
    question_index: int
    is_followup: bool
    question_text: str
    answer_text: str | None
    duration_sec: int | None
    is_timeout: bool
    status: str
    asked_at: datetime
    answered_at: datetime | None
    decision: dict | None
    has_audio: bool = False
    asr_raw_text: str | None = None
    asr_confidence: float | None = None
    speech_features: dict | None = None
    # 逐题得分：该轮全部维度评估 + 内容维均值总分（未评估时为空/None）
    evaluations: list[ReplayEvaluationOut] = Field(default_factory=list)
    total_score: float | None = None


class ReplayOut(BaseModel):
    session_id: int
    position_id: int
    position_name: str
    position_code: str
    mode: str
    difficulty: str
    interviewer_style: str
    status: str
    question_count: int
    duration_limit: int
    started_at: datetime | None
    finished_at: datetime | None
    elapsed_seconds: int
    opening_text: str | None
    total_turns: int
    followup_count: int
    turns: list[ReplayTurnOut] = Field(default_factory=list)
    degraded_events: list[DegradedEventOut] = Field(default_factory=list)
