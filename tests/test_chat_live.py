import json

import pytest
from fastapi.testclient import TestClient

from agentic_rag.domain.settings import Settings
from agentic_rag.repository.chat import InMemoryChatRepository
from agentic_rag.service.anthropic_client import AnthropicChatClient
from agentic_rag.service.chat import ChatService

_has_key = bool(Settings().anthropic_api_key.get_secret_value())

pytestmark = pytest.mark.skipif(
    not _has_key, reason="ANTHROPIC_API_KEY not set; live Anthropic call skipped"
)


def _cheap_settings() -> Settings:
    return Settings(
        anthropic_max_tokens=16,
        system_prompt="You are terse. Reply with one word.",
    )


def test_service_multi_turn_persists_history() -> None:
    settings = _cheap_settings()
    repository = InMemoryChatRepository()
    service = ChatService(AnthropicChatClient(settings), repository, settings)

    for _ in service.stream_reply("conv", "Say hello in one word."):
        pass
    for _ in service.stream_reply("conv", "Say goodbye in one word."):
        pass

    history = repository.history("conv")
    assert [m.role for m in history] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert history[0].content == "Say hello in one word."
    assert history[2].content == "Say goodbye in one word."
    assert history[1].content
    assert history[3].content


def test_chat_endpoint_streams_sse(client: TestClient) -> None:
    with client.stream(
        "POST",
        "/chat",
        json={"message": "Reply with one word."},
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())

    assert "event: conversation\n" in body
    assert "event: done\ndata: [DONE]\n\n" in body

    text_chunks = [
        json.loads(line[len("data: ") :])["text"]
        for line in body.splitlines()
        if line.startswith("data: {")
    ]
    assert any(chunk for chunk in text_chunks)
