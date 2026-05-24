from typing import Any

from anthropic import Anthropic
from anthropic.types import MessageParam

from agentic_rag.domain.classification import ClassifierRawResult, TokenUsage
from agentic_rag.domain.settings import Settings


class AnthropicClassifierClient:
    def __init__(self, settings: Settings) -> None:
        self._client = Anthropic(api_key=settings.anthropic_api_key.get_secret_value())
        self._model = settings.anthropic_model
        self._max_tokens = settings.anthropic_max_tokens
        self._temperature = settings.anthropic_temperature

    def classify(
        self,
        system: str,
        user_text: str,
        tool_name: str,
        tool_description: str,
        tool_input_schema: dict[str, Any],
        thinking_enabled: bool,
        thinking_budget_tokens: int,
    ) -> ClassifierRawResult:
        messages: list[MessageParam] = [{"role": "user", "content": user_text}]
        tools = [
            {
                "name": tool_name,
                "description": tool_description,
                "input_schema": tool_input_schema,
            }
        ]
        # Anthropic forbids forced tool_choice while extended thinking is enabled;
        # fall back to "auto" in that case and rely on the system prompt to compel the call.
        tool_choice: dict[str, Any] = (
            {"type": "auto"} if thinking_enabled else {"type": "tool", "name": tool_name}
        )

        create_kwargs: dict[str, Any] = {
            "model": self._model,
            "system": system,
            "messages": messages,
            "tools": tools,
            "tool_choice": tool_choice,
        }
        if thinking_enabled:
            # Anthropic constraint: extended thinking requires temperature=1 and
            # max_tokens strictly greater than budget_tokens.
            create_kwargs["thinking"] = {
                "type": "enabled",
                "budget_tokens": thinking_budget_tokens,
            }
            create_kwargs["temperature"] = 1.0
            create_kwargs["max_tokens"] = max(self._max_tokens, thinking_budget_tokens + 512)
        else:
            create_kwargs["temperature"] = self._temperature
            create_kwargs["max_tokens"] = self._max_tokens

        response = self._client.messages.create(**create_kwargs)

        tool_input: dict[str, Any] | None = None
        thinking_parts: list[str] = []
        for block in response.content:
            if block.type == "tool_use" and tool_input is None:
                raw_input = block.input
                # Rule 12: don't silently coerce — the schema enforces an object.
                if not isinstance(raw_input, dict):
                    raise RuntimeError("classifier tool_use input was not a JSON object")
                tool_input = raw_input
            elif block.type == "thinking":
                thinking_parts.append(block.thinking)

        if tool_input is None:
            # Rule 12: surface the failure rather than returning empty data.
            raise RuntimeError("classifier did not return a tool_use block")

        usage = TokenUsage(
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            cache_read_input_tokens=getattr(response.usage, "cache_read_input_tokens", 0) or 0,
            cache_creation_input_tokens=getattr(response.usage, "cache_creation_input_tokens", 0)
            or 0,
            thinking_tokens=0,
        )

        thinking_text = "\n".join(thinking_parts) if thinking_parts else None
        return ClassifierRawResult(
            tool_input=tool_input,
            thinking_text=thinking_text,
            usage=usage,
        )
