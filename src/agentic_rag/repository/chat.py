from collections import defaultdict

from agentic_rag.domain.chat import ChatMessage


class InMemoryChatRepository:
    """Process-lifetime chat history store.

    History lives only in this process and is lost on restart. Durable
    (Postgres-backed) storage arrives in Phase 4b.
    """

    def __init__(self) -> None:
        self._conversations: dict[str, list[ChatMessage]] = defaultdict(list)

    def history(self, conversation_id: str) -> list[ChatMessage]:
        # Return a copy so callers cannot mutate the stored conversation.
        return list(self._conversations[conversation_id])

    def append(self, conversation_id: str, message: ChatMessage) -> None:
        self._conversations[conversation_id].append(message)
