from typing import Literal
from pydantic import BaseModel, Field, field_validator


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class ChatStreamRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    history: list[ChatMessage] = Field(default_factory=list, max_length=6)

    @field_validator("query")
    @classmethod
    def strip_and_validate_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Query cannot be empty or whitespace only.")
        return cleaned


class SourceTrace(BaseModel):
    parent_id: str
    doc_id: str
    title: str
    section_heading: str
    rerank_score: int


class PipelineTraceEvent(BaseModel):
    cache_hit: bool
    cache_sim: float
    raw_query: str
    standalone_query: str
    inferred_category: str | None
    sources: list[SourceTrace]
    rewrite_ms: float
    cache_ms: float
    retrieval_ms: float
    rerank_ms: float