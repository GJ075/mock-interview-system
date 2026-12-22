from pydantic import BaseModel


class PositionOverviewOut(BaseModel):
    positions: int
    skill_nodes: int
    questions: int
    knowledge_docs: int
    knowledge_chunks: int
    resources: int
    competency_models: int
