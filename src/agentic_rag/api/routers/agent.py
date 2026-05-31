from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from agentic_rag.api.routers.health import get_settings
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

router = APIRouter()


def get_agent_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AgentService:
    file_repository = FileRepository(settings.agent_file_root)
    registry = ToolRegistry([GetTimeTool(), CalculatorTool(), ReadFileTool(file_repository)])
    client = AnthropicAgentClient(settings)
    return AgentService(client, registry, settings)


@router.post("/agent", response_model=AgentResponse)
def agent(
    request: AgentRequest,
    service: Annotated[AgentService, Depends(get_agent_service)],
) -> AgentResponse:
    try:
        return service.run(request)
    except ValidationError as exc:
        raise HTTPException(
            status_code=502,
            detail="agent returned malformed tool input",
        ) from exc
