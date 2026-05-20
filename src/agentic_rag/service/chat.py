from collections.abc import Iterator

from anthropic.types import MessageParam

from agentic_rag.domain.chat import ChatMessage
from agentic_rag.domain.settings import Settings
from agentic_rag.repository.chat import InMemoryChatRepository
from agentic_rag.service.anthropic_client import AnthropicChatClient


class ChatService:
    def __init__(
        self,
        client: AnthropicChatClient,
        repository: InMemoryChatRepository,
        settings: Settings,
    ) -> None:
        self._client = client
        self._repository = repository
        self._system_prompt = settings.system_prompt

    def stream_reply(self, conversation_id: str, user_message: str) -> Iterator[str]:
        history = self._repository.history(conversation_id)
        messages: list[MessageParam] = [{"role": m.role, "content": m.content} for m in history]
        messages.append({"role": "user", "content": user_message})

        chunks: list[str] = []
        for chunk in self._client.stream(self._system_prompt, messages):
            chunks.append(chunk)
            yield chunk

        # Persist only after the stream completes: a failed call raises and
        # leaves history unchanged rather than recording a partial turn.
        self._repository.append(conversation_id, ChatMessage(role="user", content=user_message))
        self._repository.append(
            conversation_id,
            ChatMessage(role="assistant", content="".join(chunks)),
        )
