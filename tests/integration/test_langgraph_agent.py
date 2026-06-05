import pytest
from fastapi.testclient import TestClient

from agentic_rag.domain.agent import AgentRequest, LangGraphAgentRequest, LangGraphAgentResponse
from agentic_rag.domain.settings import Settings
from agentic_rag.repository.file import FileRepository
from agentic_rag.service.agent import AgentService
from agentic_rag.service.anthropic_agent_client import AnthropicAgentClient
from agentic_rag.service.langgraph_agent import LangGraphAgentService
from agentic_rag.service.tools import (
    CalculatorTool,
    GetTimeTool,
    ReadFileTool,
    ToolRegistry,
)

_has_key = bool(Settings().anthropic_api_key.get_secret_value())

pytestmark = pytest.mark.skipif(
    not _has_key, reason="ANTHROPIC_API_KEY not set; live Anthropic call skipped"
)


def _build_registry(settings: Settings) -> ToolRegistry:
    file_repository = FileRepository(settings.agent_file_root)
    return ToolRegistry([GetTimeTool(), CalculatorTool(), ReadFileTool(file_repository)])


def test_langgraph_matches_raw_on_calculator() -> None:
    settings = Settings()
    raw_service = AgentService(AnthropicAgentClient(settings), _build_registry(settings), settings)
    lg_service = LangGraphAgentService(settings, _build_registry(settings))

    raw_result = raw_service.run(AgentRequest(message="What is 17*23?"))
    lg_result = lg_service.run(LangGraphAgentRequest(message="What is 17*23?"))

    assert "391" in raw_result.answer
    assert "391" in lg_result.answer
    raw_tool_names = {c.name for step in raw_result.steps for c in step.tool_calls}
    lg_tool_names = {c.name for step in lg_result.steps for c in step.tool_calls}
    assert "calculator" in raw_tool_names
    assert "calculator" in lg_tool_names
    assert raw_result.total_usage.input_tokens > 0
    assert lg_result.total_usage.input_tokens > 0


def test_langgraph_endpoint_round_trip(client: TestClient) -> None:
    response = client.post("/agent/langgraph", json={"message": "What is 17*23?"})

    assert response.status_code == 200
    body = LangGraphAgentResponse.model_validate(response.json())
    assert len(body.steps) > 0
    assert body.stop_reason
    assert body.thread_id


def test_langgraph_hitl_interrupt_and_resume(client: TestClient) -> None:
    start = client.post(
        "/agent/langgraph",
        json={"message": "What is 17*23?", "human_in_the_loop": True},
    )
    assert start.status_code == 200
    started = LangGraphAgentResponse.model_validate(start.json())
    assert started.interrupted is True
    assert started.thread_id
    for step in started.steps:
        assert step.tool_results == []

    resumed = client.post(
        "/agent/langgraph/resume",
        json={"thread_id": started.thread_id, "approve": True},
    )
    assert resumed.status_code == 200
    body = LangGraphAgentResponse.model_validate(resumed.json())
    assert body.answer
    assert body.interrupted is False
