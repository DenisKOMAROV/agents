# Deliberate exception to AGENTS.md Rule 2 (no mocks): the agent loop's
# max-iteration guard and tool-error path cannot be triggered reliably by a
# live, non-deterministic model. A scripted client lets us assert those
# branches offline, without a key or network. Requested explicitly by the user.
from collections.abc import Iterator
from typing import Any

from anthropic.types import (
    Message,
    MessageParam,
    TextBlock,
    ToolUseBlock,
    Usage,
)

from agentic_rag.domain.agent import AgentRequest
from agentic_rag.domain.settings import Settings
from agentic_rag.service.agent import AgentService
from agentic_rag.service.anthropic_agent_client import AnthropicAgentClient
from agentic_rag.service.tools import GetTimeTool, ToolRegistry


class _ScriptedAgentClient(AnthropicAgentClient):
    def __init__(self, responses: list[Message]) -> None:
        self._responses: Iterator[Message] = iter(responses)

    def create(
        self,
        system: str,
        messages: list[MessageParam],
        tools: list[dict[str, Any]],
    ) -> Message:
        return next(self._responses)


def _usage() -> Usage:
    return Usage(input_tokens=10, output_tokens=5)


def _tool_use_message(tool_id: str, name: str, tool_input: dict[str, Any]) -> Message:
    return Message(
        id="msg_test",
        content=[ToolUseBlock(type="tool_use", id=tool_id, name=name, input=tool_input)],
        model="claude-test",
        role="assistant",
        stop_reason="tool_use",
        stop_sequence=None,
        type="message",
        usage=_usage(),
    )


def _text_message(text: str) -> Message:
    return Message(
        id="msg_test",
        content=[TextBlock(type="text", text=text, citations=None)],
        model="claude-test",
        role="assistant",
        stop_reason="end_turn",
        stop_sequence=None,
        type="message",
        usage=_usage(),
    )


def _service(client: AnthropicAgentClient, max_iterations: int) -> AgentService:
    registry = ToolRegistry([GetTimeTool()])
    return AgentService(client, registry, Settings(agent_max_iterations=max_iterations))


def test_loop_stops_at_max_iterations() -> None:
    # The model never stops calling a tool; the guard must cut the loop off.
    responses = [_tool_use_message(f"t{i}", "get_time", {}) for i in range(3)]
    service = _service(_ScriptedAgentClient(responses), max_iterations=3)

    result = service.run(AgentRequest(message="loop forever"))

    assert result.stop_reason == "max_iterations"
    assert len(result.steps) == 3
    assert all(step.tool_results[0].is_error is False for step in result.steps)


def test_tool_error_is_fed_back_and_loop_continues() -> None:
    responses = [
        _tool_use_message("t0", "does_not_exist", {}),
        _text_message("All done."),
    ]
    service = _service(_ScriptedAgentClient(responses), max_iterations=5)

    result = service.run(AgentRequest(message="call a missing tool"))

    assert result.stop_reason == "end_turn"
    assert result.answer == "All done."
    assert len(result.steps) == 2
    error_result = result.steps[0].tool_results[0]
    assert error_result.is_error is True
    assert "does_not_exist" in error_result.content
