from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from agentic_rag.domain.usage import TokenUsage


class AgentRequest(BaseModel):
    message: str = Field(min_length=1)


class ToolCall(BaseModel):
    id: str
    name: str
    input: dict[str, Any]


class ToolResult(BaseModel):
    tool_use_id: str
    name: str
    content: str
    is_error: bool = False


class AgentStep(BaseModel):
    assistant_text: str | None
    tool_calls: list[ToolCall]
    tool_results: list[ToolResult]
    usage: TokenUsage


class AgentResponse(BaseModel):
    answer: str
    steps: list[AgentStep]
    total_usage: TokenUsage
    stop_reason: str


class LangGraphAgentRequest(BaseModel):
    message: str = Field(min_length=1)
    thread_id: str | None = None
    human_in_the_loop: bool | None = None


class LangGraphResumeRequest(BaseModel):
    thread_id: str = Field(min_length=1)
    approve: bool = True


class LangGraphAgentResponse(BaseModel):
    answer: str
    steps: list[AgentStep]
    total_usage: TokenUsage
    stop_reason: str
    thread_id: str
    interrupted: bool = False


class CalculatorInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expression: str = Field(min_length=1)

    @classmethod
    def tool_input_schema(cls) -> dict[str, Any]:
        schema = cls.model_json_schema()
        schema.pop("title", None)
        schema["additionalProperties"] = False
        return schema


class ReadFileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1)

    @classmethod
    def tool_input_schema(cls) -> dict[str, Any]:
        schema = cls.model_json_schema()
        schema.pop("title", None)
        schema["additionalProperties"] = False
        return schema


class GetTimeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @classmethod
    def tool_input_schema(cls) -> dict[str, Any]:
        schema = cls.model_json_schema()
        schema.pop("title", None)
        schema["additionalProperties"] = False
        return schema
