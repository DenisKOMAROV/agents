from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TicketCategory(StrEnum):
    bug = "bug"
    feature_request = "feature_request"
    billing = "billing"
    account = "account"
    other = "other"


class TicketPriority(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"


class Classification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: TicketCategory
    priority: TicketPriority
    summary: str = Field(min_length=1, max_length=300)
    confidence: float = Field(ge=0.0, le=1.0)

    @classmethod
    def tool_input_schema(cls) -> dict[str, Any]:
        schema = cls.model_json_schema()
        schema.pop("title", None)
        schema["additionalProperties"] = False
        return schema


class ThinkingConfig(BaseModel):
    enabled: bool = False
    budget_tokens: int | None = None


class ClassifyRequest(BaseModel):
    text: str = Field(min_length=1)
    thinking: ThinkingConfig = Field(default_factory=ThinkingConfig)


class TokenUsage(BaseModel):
    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    thinking_tokens: int = 0


class ClassifierRawResult(BaseModel):
    tool_input: dict[str, Any]
    thinking_text: str | None
    usage: TokenUsage


class ClassifyResponse(BaseModel):
    classification: Classification
    thinking: str | None
    usage: TokenUsage
