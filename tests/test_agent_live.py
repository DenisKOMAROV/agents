import pytest
from fastapi.testclient import TestClient

from agentic_rag.domain.agent import AgentRequest, AgentResponse
from agentic_rag.domain.settings import Settings
from agentic_rag.repository.file import FileRepository
from agentic_rag.service.agent import AgentService
from agentic_rag.service.anthropic_agent_client import AnthropicAgentClient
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


def _build_service(settings: Settings) -> AgentService:
    file_repository = FileRepository(settings.agent_file_root)
    registry = ToolRegistry([GetTimeTool(), CalculatorTool(), ReadFileTool(file_repository)])
    return AgentService(AnthropicAgentClient(settings), registry, settings)


def test_agent_uses_calculator() -> None:
    settings = Settings()
    service = _build_service(settings)

    result = service.run(AgentRequest(message="What is 17*23?"))

    tool_names = [call.name for step in result.steps for call in step.tool_calls]
    assert "calculator" in tool_names
    assert "391" in result.answer
    assert result.total_usage.input_tokens > 0


def test_agent_endpoint_round_trip(client: TestClient) -> None:
    response = client.post("/agent", json={"message": "What is 17*23?"})

    assert response.status_code == 200
    body = AgentResponse.model_validate(response.json())
    assert len(body.steps) > 0
    assert body.stop_reason
