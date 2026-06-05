import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

from agentic_rag.api.routers.health import get_settings
from agentic_rag.domain.agent import (
    LangGraphAgentRequest,
    LangGraphAgentResponse,
    LangGraphResumeRequest,
)
from agentic_rag.domain.settings import Settings
from agentic_rag.repository.file import FileRepository
from agentic_rag.service.langgraph_agent import LangGraphAgentService
from agentic_rag.service.tools import (
    CalculatorTool,
    GetTimeTool,
    ReadFileTool,
    ToolRegistry,
)

router = APIRouter()

# MemorySaver lives on the service; we cache by Settings identity so that
# /resume sees the checkpoint written by the initial POST in the same process.
_services: dict[int, LangGraphAgentService] = {}


def get_langgraph_agent_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> LangGraphAgentService:
    key = id(settings)
    cached = _services.get(key)
    if cached is not None:
        return cached
    file_repository = FileRepository(settings.agent_file_root)
    registry = ToolRegistry([GetTimeTool(), CalculatorTool(), ReadFileTool(file_repository)])
    service = LangGraphAgentService(settings, registry)
    _services[key] = service
    return service


@router.post("/agent/langgraph", response_model=LangGraphAgentResponse)
def langgraph_agent(
    request: LangGraphAgentRequest,
    service: Annotated[LangGraphAgentService, Depends(get_langgraph_agent_service)],
) -> LangGraphAgentResponse:
    try:
        return service.run(request)
    except ValidationError as exc:
        raise HTTPException(
            status_code=502,
            detail="agent returned malformed tool input",
        ) from exc


@router.get("/agent/langgraph/stream")
def langgraph_agent_stream(
    service: Annotated[LangGraphAgentService, Depends(get_langgraph_agent_service)],
    message: Annotated[str, Query(min_length=1)],
    thread_id: Annotated[str | None, Query()] = None,
    human_in_the_loop: Annotated[bool | None, Query()] = None,
) -> StreamingResponse:
    request = LangGraphAgentRequest(
        message=message,
        thread_id=thread_id,
        human_in_the_loop=human_in_the_loop,
    )

    async def event_stream() -> AsyncIterator[str]:
        interrupted_thread: str | None = None
        async for event in service.stream_events(request):
            name = event.get("event", "")
            if name == "thread":
                yield f"event: thread\ndata: {event['thread_id']}\n\n"
            elif name == "interrupt":
                interrupted_thread = str(event.get("thread_id", ""))
            else:
                yield f"data: {json.dumps(event)}\n\n"
        if interrupted_thread is not None:
            yield f"event: interrupt\ndata: {interrupted_thread}\n\n"
        else:
            yield "event: done\ndata: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/agent/langgraph/resume", response_model=LangGraphAgentResponse)
def langgraph_agent_resume(
    request: LangGraphResumeRequest,
    service: Annotated[LangGraphAgentService, Depends(get_langgraph_agent_service)],
) -> LangGraphAgentResponse:
    try:
        return service.resume(request.thread_id, request.approve)
    except ValidationError as exc:
        raise HTTPException(
            status_code=502,
            detail="agent returned malformed tool input",
        ) from exc
