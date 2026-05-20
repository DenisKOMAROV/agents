import pytest
from pydantic import ValidationError

from agentic_rag.domain.chat import ChatMessage, ChatTurnRequest


def test_chat_message_rejects_invalid_role() -> None:
    with pytest.raises(ValidationError):
        ChatMessage(role="system", content="nope")  # type: ignore[arg-type]  # reason: deliberately invalid role to assert validation


def test_chat_turn_request_defaults_conversation_id_to_none() -> None:
    request = ChatTurnRequest(message="hello")

    assert request.conversation_id is None
