import logging

from anthropic.types import Message, MessageParam, ToolResultBlockParam

from agentic_rag.domain.agent import (
    AgentRequest,
    AgentResponse,
    AgentStep,
    ToolCall,
    ToolResult,
)
from agentic_rag.domain.settings import Settings
from agentic_rag.domain.usage import TokenUsage
from agentic_rag.service.anthropic_agent_client import AnthropicAgentClient
from agentic_rag.service.tools import ToolRegistry
from agentic_rag.service.usage import token_usage_from

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a tool-using assistant. You have three tools: `get_time` returns the "
    "current UTC time, `calculator` evaluates a basic arithmetic expression, and "
    "`read_file` reads a text file from the data directory. Use a tool whenever it "
    "lets you answer accurately instead of guessing. When you have enough "
    "information, reply directly with the final answer."
)


class AgentService:
    def __init__(
        self,
        client: AnthropicAgentClient,
        registry: ToolRegistry,
        settings: Settings,
    ) -> None:
        self._client = client
        self._registry = registry
        self._max_iterations = settings.agent_max_iterations

    def run(self, request: AgentRequest) -> AgentResponse:
        messages: list[MessageParam] = [{"role": "user", "content": request.message}]
        steps: list[AgentStep] = []
        answer = ""
        stop_reason = "max_iterations"

        for _ in range(self._max_iterations):
            response = self._client.create(SYSTEM_PROMPT, messages, self._registry.specs())
            assistant_text = _extract_text(response)
            tool_calls = _extract_tool_calls(response)
            usage = token_usage_from(response.usage)
            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason != "tool_use":
                stop_reason = response.stop_reason or "end_turn"
                answer = assistant_text or ""
                steps.append(
                    AgentStep(
                        assistant_text=assistant_text,
                        tool_calls=tool_calls,
                        tool_results=[],
                        usage=usage,
                    )
                )
                break

            tool_results = [self._dispatch_one(call) for call in tool_calls]
            messages.append(
                {
                    "role": "user",
                    "content": [_tool_result_block(result) for result in tool_results],
                }
            )
            steps.append(
                AgentStep(
                    assistant_text=assistant_text,
                    tool_calls=tool_calls,
                    tool_results=tool_results,
                    usage=usage,
                )
            )
            answer = assistant_text or ""

        total_usage = _sum_usage(steps)
        return AgentResponse(
            answer=answer,
            steps=steps,
            total_usage=total_usage,
            stop_reason=stop_reason,
        )

    def _dispatch_one(self, call: ToolCall) -> ToolResult:
        logger.info("tool call: name=%s id=%s input=%s", call.name, call.id, call.input)
        try:
            content = self._registry.dispatch(call.name, call.input)
        except Exception as exc:
            logger.exception("tool call failed: name=%s id=%s", call.name, call.id)
            return ToolResult(
                tool_use_id=call.id,
                name=call.name,
                content=str(exc),
                is_error=True,
            )
        logger.info("tool result: name=%s id=%s content=%s", call.name, call.id, content)
        return ToolResult(tool_use_id=call.id, name=call.name, content=content)


def _extract_text(response: Message) -> str | None:
    parts = [block.text for block in response.content if block.type == "text"]
    return "\n".join(parts) if parts else None


def _extract_tool_calls(response: Message) -> list[ToolCall]:
    calls: list[ToolCall] = []
    for block in response.content:
        if block.type != "tool_use":
            continue
        if not isinstance(block.input, dict):
            raise RuntimeError("agent tool_use input was not a JSON object")
        calls.append(ToolCall(id=block.id, name=block.name, input=block.input))
    return calls


def _tool_result_block(result: ToolResult) -> ToolResultBlockParam:
    return {
        "type": "tool_result",
        "tool_use_id": result.tool_use_id,
        "content": result.content,
        "is_error": result.is_error,
    }


def _sum_usage(steps: list[AgentStep]) -> TokenUsage:
    return TokenUsage(
        input_tokens=sum(step.usage.input_tokens for step in steps),
        output_tokens=sum(step.usage.output_tokens for step in steps),
        cache_read_input_tokens=sum(step.usage.cache_read_input_tokens for step in steps),
        cache_creation_input_tokens=sum(step.usage.cache_creation_input_tokens for step in steps),
        thinking_tokens=sum(step.usage.thinking_tokens for step in steps),
    )
