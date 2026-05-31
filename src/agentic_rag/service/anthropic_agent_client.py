from typing import Any, cast

from anthropic import Anthropic
from anthropic.types import Message, MessageParam, ToolParam

from agentic_rag.domain.settings import Settings


class AnthropicAgentClient:
    def __init__(self, settings: Settings) -> None:
        self._client = Anthropic(api_key=settings.anthropic_api_key.get_secret_value())
        self._model = settings.anthropic_model
        self._max_tokens = settings.anthropic_max_tokens
        self._temperature = settings.anthropic_temperature

    def create(
        self,
        system: str,
        messages: list[MessageParam],
        tools: list[dict[str, Any]],
    ) -> Message:
        return self._client.messages.create(
            model=self._model,
            max_tokens=self._max_tokens,
            temperature=self._temperature,
            system=system,
            messages=messages,
            tools=cast(list[ToolParam], tools),
        )
