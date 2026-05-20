from collections.abc import Iterator

from anthropic import Anthropic
from anthropic.types import MessageParam, TextBlockParam

from agentic_rag.domain.settings import Settings


class AnthropicChatClient:
    def __init__(self, settings: Settings) -> None:
        self._client = Anthropic(api_key=settings.anthropic_api_key.get_secret_value())
        self._model = settings.anthropic_model
        self._max_tokens = settings.anthropic_max_tokens
        self._temperature = settings.anthropic_temperature

    def stream(self, system: str, messages: list[MessageParam]) -> Iterator[str]:
        system_blocks: list[TextBlockParam] = [
            # The system prompt is the stable request prefix. Caching it cuts
            # cost/latency once it grows with retrieval context (Phase 4+).
            {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
        ]
        with self._client.messages.stream(
            model=self._model,
            max_tokens=self._max_tokens,
            temperature=self._temperature,
            system=system_blocks,
            messages=messages,
        ) as stream:
            yield from stream.text_stream
