from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

QuestionCategory = Literal["tech", "project", "scenario", "behavior"]
ResourceType = Literal["知识点", "面试题", "沟通技巧"]


def _clean_required(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("字段不能为空")
    return cleaned


class PositionBase(BaseModel):
    code: str = Field(min_length=2, max_length=32, pattern=r"^[a-z0-9][a-z0-9_-]{1,31}$")
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=5000)
    tech_stack: list[str] = Field(default_factory=list, max_length=50)
    interview_template: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: Any) -> Any:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("name", "description")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("tech_stack")
    @classmethod
    def clean_tech_stack(cls, value: list[str]) -> list[str]:
        cleaned = []
        for item in value:
            normalized = item.strip()
            if not normalized:
                raise ValueError("技术栈标签不能为空")
            cleaned.append(normalized)
        return list(dict.fromkeys(cleaned))


class PositionCreate(PositionBase):
    pass


class PositionUpdate(BaseModel):
    code: str | None = Field(
        default=None,
        min_length=2,
        max_length=32,
        pattern=r"^[a-z0-9][a-z0-9_-]{1,31}$",
    )
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, min_length=1, max_length=5000)
    tech_stack: list[str] | None = Field(default=None, max_length=50)
    interview_template: dict[str, Any] | None = None
    is_active: bool | None = None

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: Any) -> Any:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("name", "description")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return _clean_required(value)

    @field_validator("tech_stack")
    @classmethod
    def clean_tech_stack(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return PositionBase.clean_tech_stack(value)


class PositionOut(PositionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class SkillNodeCreate(BaseModel):
    parent_id: int | None = Field(default=None, ge=1)
    name: str = Field(min_length=1, max_length=100)
    weight: float = Field(default=1.0, gt=0, le=10)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return value.strip()


class SkillNodeUpdate(BaseModel):
    parent_id: int | None = Field(default=None, ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    weight: float | None = Field(default=None, gt=0, le=10)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        return _clean_required(value)


class SkillNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position_id: int
    parent_id: int | None
    name: str
    weight: float


class SkillTreeNode(BaseModel):
    id: int
    name: str
    weight: float
    parent_id: int | None = None
    children: list["SkillTreeNode"] = Field(default_factory=list)


class SkillTreeOut(BaseModel):
    position_id: int
    position_code: str
    position_name: str
    total_nodes: int
    tree: list[SkillTreeNode]


class CompetencyCreate(BaseModel):
    dimension: str = Field(min_length=1, max_length=64)
    weight: float = Field(ge=0, le=1)
    anchors: dict[str, str]

    @field_validator("dimension")
    @classmethod
    def strip_dimension(cls, value: str) -> str:
        return value.strip()

    @field_validator("anchors")
    @classmethod
    def validate_anchors(cls, value: dict[str, str]) -> dict[str, str]:
        cleaned: dict[str, str] = {}
        for level in ("1", "3", "5"):
            text = (value.get(level) or "").strip()
            if not text:
                raise ValueError("anchors 必须包含 1/3/5 档行为锚点")
            cleaned[level] = text
        return cleaned


class CompetencyUpdate(BaseModel):
    dimension: str | None = Field(default=None, min_length=1, max_length=64)
    weight: float | None = Field(default=None, ge=0, le=1)
    anchors: dict[str, str] | None = None

    @field_validator("dimension")
    @classmethod
    def strip_dimension(cls, value: str | None) -> str | None:
        return _clean_required(value)

    @field_validator("anchors")
    @classmethod
    def validate_anchors(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        return CompetencyCreate.validate_anchors(value)


class CompetencyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position_id: int
    dimension: str
    weight: float
    anchors: dict[str, str]


class QuestionBase(BaseModel):
    position_id: int = Field(ge=1)
    skill_node_id: int = Field(ge=1)
    category: QuestionCategory
    difficulty: int = Field(ge=1, le=5)
    stem: str = Field(min_length=5, max_length=2000)
    reference_points: list[str] = Field(min_length=3, max_length=6)
    followup_hints: list[str] = Field(min_length=1, max_length=2)

    @field_validator("stem")
    @classmethod
    def strip_stem(cls, value: str) -> str:
        return value.strip()

    @field_validator("reference_points")
    @classmethod
    def clean_reference_points(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value]
        if any(not item for item in cleaned):
            raise ValueError("参考要点不能包含空条目")
        cleaned = list(dict.fromkeys(cleaned))
        if not 3 <= len(cleaned) <= 6:
            raise ValueError("参考要点需为 3-6 条")
        return cleaned

    @field_validator("followup_hints")
    @classmethod
    def clean_followup_hints(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value]
        if any(not item for item in cleaned):
            raise ValueError("追问提示不能包含空条目")
        cleaned = list(dict.fromkeys(cleaned))
        if not 1 <= len(cleaned) <= 2:
            raise ValueError("追问提示需为 1-2 条")
        return cleaned


class QuestionCreate(QuestionBase):
    pass


class QuestionUpdate(BaseModel):
    position_id: int | None = Field(default=None, ge=1)
    skill_node_id: int | None = Field(default=None, ge=1)
    category: QuestionCategory | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
    stem: str | None = Field(default=None, min_length=5, max_length=2000)
    reference_points: list[str] | None = Field(default=None, min_length=3, max_length=6)
    followup_hints: list[str] | None = Field(default=None, min_length=1, max_length=2)

    @field_validator("stem")
    @classmethod
    def strip_stem(cls, value: str | None) -> str | None:
        return _clean_required(value)

    @field_validator("reference_points")
    @classmethod
    def clean_reference_points(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return QuestionBase.clean_reference_points(value)

    @field_validator("followup_hints")
    @classmethod
    def clean_followup_hints(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return QuestionBase.clean_followup_hints(value)


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position_id: int
    skill_node_id: int
    category: QuestionCategory
    difficulty: int
    stem: str
    reference_points: list[str]
    followup_hints: list[str]
    created_at: datetime
    updated_at: datetime


class QuestionImportItem(BaseModel):
    skill_node_path: str = Field(min_length=1, max_length=255)
    category: QuestionCategory
    difficulty: int = Field(ge=1, le=5)
    stem: str = Field(min_length=5, max_length=2000)
    reference_points: list[str] = Field(min_length=3, max_length=6)
    followup_hints: list[str] = Field(min_length=1, max_length=2)

    @field_validator("skill_node_path", "stem")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("reference_points", "followup_hints")
    @classmethod
    def clean_lists(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value]
        if any(not item for item in cleaned):
            raise ValueError("列表项不能为空")
        return list(dict.fromkeys(cleaned))


class QuestionImportRequest(BaseModel):
    position_id: int | None = Field(default=None, ge=1)
    position_code: str | None = Field(default=None, min_length=2, max_length=32)
    questions: list[QuestionImportItem] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def require_position(self) -> "QuestionImportRequest":
        if self.position_id is None and not (self.position_code or "").strip():
            raise ValueError("position_id 与 position_code 至少提供一个")
        return self


class QuestionImportOut(BaseModel):
    created: int
    question_ids: list[int]


class ResourceCreate(BaseModel):
    skill_node_id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=255)
    type: ResourceType
    url: str | None = Field(default=None, max_length=1000)
    content: str | None = Field(default=None, max_length=10000)
    reason_template: str = Field(min_length=1, max_length=1000)

    @field_validator("title", "reason_template")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("url", "content")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def require_location(self) -> "ResourceCreate":
        if not self.url and not self.content:
            raise ValueError("url 与 content 至少提供一个")
        return self


class ResourceUpdate(BaseModel):
    skill_node_id: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=255)
    type: ResourceType | None = None
    url: str | None = Field(default=None, max_length=1000)
    content: str | None = Field(default=None, max_length=10000)
    reason_template: str | None = Field(default=None, min_length=1, max_length=1000)

    @field_validator("title", "reason_template")
    @classmethod
    def strip_required_text(cls, value: str | None) -> str | None:
        return _clean_required(value)

    @field_validator("url", "content")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    skill_node_id: int
    title: str
    type: ResourceType
    url: str | None
    content: str | None
    reason_template: str
    created_at: datetime
    updated_at: datetime


class KnowledgeImportRequest(BaseModel):
    position_id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=255)
    source: str = Field(min_length=1, max_length=500)
    content: str = Field(min_length=50, max_length=100000)
    replace: bool = True

    @field_validator("title", "source", "content")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class KnowledgeImportOut(BaseModel):
    doc_id: int
    position_id: int
    title: str
    source: str
    chunk_count: int
    embedding_model: str


class KnowledgeDocAdminOut(BaseModel):
    id: int
    position_id: int
    title: str
    source: str
    embedding_model: str
    chunk_count: int
    created_at: datetime


class KnowledgeSearchRequest(BaseModel):
    position_id: int = Field(ge=1)
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        return value.strip()


class KnowledgeSearchResult(BaseModel):
    chunk_id: int
    doc_id: int
    doc_title: str
    source: str
    chunk_index: int
    content: str
    similarity: float
    embedding_model: str


class KnowledgeSearchOut(BaseModel):
    query: str
    position_id: int
    embedding_model: str
    embedding_mode: str = ""
    rag_semantic: bool = True
    rag_mode_label: str = ""
    min_similarity: float = 0.0
    filtered_below_threshold: int = 0
    results: list[KnowledgeSearchResult]


SkillTreeNode.model_rebuild()
