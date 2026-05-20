import json
import uuid
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from agentic_rag.api.routers.health import get_settings
from agentic_rag.domain.chat import ChatTurnRequest
from agentic_rag.domain.settings import Settings
from agentic_rag.repository.chat import InMemoryChatRepository
from agentic_rag.service.anthropic_client import AnthropicChatClient
from agentic_rag.service.chat import ChatService

# Module-level so the in-memory store outlives a single request; multi-turn
# history would otherwise reset on every call.
_repository = InMemoryChatRepository()

router = APIRouter()


def get_chat_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ChatService:
    return ChatService(AnthropicChatClient(settings), _repository, settings)


@router.post("/chat")
def chat(
    request: ChatTurnRequest,
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> StreamingResponse:
    conversation_id = request.conversation_id or uuid.uuid4().hex

    def event_stream() -> Iterator[str]:
        yield f"event: conversation\ndata: {conversation_id}\n\n"
        for chunk in service.stream_reply(conversation_id, request.message):
            # JSON-encode each chunk: raw tokens contain newlines that would
            # otherwise break SSE `data:` framing.
            yield f"data: {json.dumps({'text': chunk})}\n\n"
        yield "event: done\ndata: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
