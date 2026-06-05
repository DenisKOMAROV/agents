import logging
from collections.abc import AsyncIterator
from typing import Annotated, Any, TypedDict, cast
from uuid import uuid4

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph

from agentic_rag.domain.agent import (
    AgentStep,
    LangGraphAgentRequest,
    LangGraphAgentResponse,
    ToolCall,
    ToolResult,
)
from agentic_rag.domain.settings import Settings
from agentic_rag.domain.usage import TokenUsage
from agentic_rag.service.tools import ToolRegistry

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a tool-using assistant. You have three tools: `get_time` returns the "
    "current UTC time, `calculator` evaluates a basic arithmetic expression, and "
    "`read_file` reads a text file from the data directory. Use a tool whenever it "
    "lets you answer accurately instead of guessing. When you have enough "
    "information, reply directly with the final answer."
)


class LangGraphAgentState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    tool_calls: list[ToolCall]
    tool_results: list[ToolResult]
    usages: list[TokenUsage]
    final_answer: str
    stop_reason: str


class LangGraphAgentService:
    def __init__(self, settings: Settings, registry: ToolRegistry) -> None:
        self._settings = settings
        self._registry = registry
        self._model = ChatAnthropic(
            model_name=settings.anthropic_model,
            api_key=settings.anthropic_api_key,
            max_tokens_to_sample=settings.anthropic_max_tokens,
            temperature=settings.anthropic_temperature,
            timeout=None,
            stop=None,
        )
        self._bound = self._model.bind_tools(registry.specs())
        self._checkpointer = MemorySaver()
        self._graphs: dict[bool, CompiledStateGraph[Any, Any, Any, Any]] = {}

    def _compile(self, human_in_the_loop: bool) -> CompiledStateGraph[Any, Any, Any, Any]:
        if human_in_the_loop in self._graphs:
            return self._graphs[human_in_the_loop]
        graph: StateGraph[Any, Any, Any, Any] = StateGraph(LangGraphAgentState)
        graph.add_node("call_model", self._call_model)
        graph.add_node("dispatch_tools", self._dispatch_tools)
        graph.add_edge(START, "call_model")
        graph.add_conditional_edges(
            "call_model",
            _should_continue,
            {"dispatch_tools": "dispatch_tools", "end": END},
        )
        graph.add_edge("dispatch_tools", "call_model")
        interrupts = ["dispatch_tools"] if human_in_the_loop else []
        compiled = graph.compile(
            checkpointer=self._checkpointer,
            interrupt_before=interrupts,
        )
        self._graphs[human_in_the_loop] = compiled
        return compiled

    def _call_model(self, state: LangGraphAgentState) -> dict[str, Any]:
        ai = self._bound.invoke([_system_message(), *state["messages"]])
        usage = _to_token_usage(ai)
        calls = _to_tool_calls(ai)
        update: dict[str, Any] = {
            "messages": [ai],
            "tool_calls": [*state.get("tool_calls", []), *calls],
            "usages": [*state.get("usages", []), usage],
        }
        if not calls:
            update["final_answer"] = _extract_text(ai)
            update["stop_reason"] = _stop_reason(ai)
        return update

    def _dispatch_tools(self, state: LangGraphAgentState) -> dict[str, Any]:
        last = state["messages"][-1]
        if not isinstance(last, AIMessage):
            raise RuntimeError("dispatch_tools called without a preceding AIMessage")
        new_messages: list[BaseMessage] = []
        new_results: list[ToolResult] = []
        for raw_call in last.tool_calls:
            call_id = str(raw_call.get("id") or "")
            name = str(raw_call.get("name") or "")
            args_obj = raw_call.get("args") or {}
            args: dict[str, Any] = dict(args_obj) if isinstance(args_obj, dict) else {}
            result = self._run_one(call_id, name, args)
            new_results.append(result)
            new_messages.append(
                ToolMessage(
                    content=result.content,
                    tool_call_id=call_id,
                    name=name,
                    status="error" if result.is_error else "success",
                )
            )
        return {
            "messages": new_messages,
            "tool_results": [*state.get("tool_results", []), *new_results],
        }

    def _run_one(self, call_id: str, name: str, args: dict[str, Any]) -> ToolResult:
        logger.info("tool call: name=%s id=%s input=%s", name, call_id, args)
        try:
            content = self._registry.dispatch(name, args)
        except Exception as exc:
            logger.exception("tool call failed: name=%s id=%s", name, call_id)
            return ToolResult(tool_use_id=call_id, name=name, content=str(exc), is_error=True)
        logger.info("tool result: name=%s id=%s content=%s", name, call_id, content)
        return ToolResult(tool_use_id=call_id, name=name, content=content)

    def run(self, request: LangGraphAgentRequest) -> LangGraphAgentResponse:
        thread_id = request.thread_id or uuid4().hex
        hitl = self._resolve_hitl(request.human_in_the_loop)
        graph = self._compile(hitl)
        config = self._config(thread_id)
        initial: dict[str, Any] = {"messages": [HumanMessage(content=request.message)]}
        graph.invoke(initial, config=config)
        return self._snapshot_response(graph, thread_id, config)

    def resume(self, thread_id: str, approve: bool) -> LangGraphAgentResponse:
        graph = self._compile(human_in_the_loop=True)
        config = self._config(thread_id)
        if approve:
            graph.invoke(None, config=config)
            return self._snapshot_response(graph, thread_id, config)
        self._inject_refusal(graph, config)
        return self._snapshot_response(graph, thread_id, config)

    async def stream_events(self, request: LangGraphAgentRequest) -> AsyncIterator[dict[str, Any]]:
        thread_id = request.thread_id or uuid4().hex
        hitl = self._resolve_hitl(request.human_in_the_loop)
        graph = self._compile(hitl)
        config = self._config(thread_id)
        initial: dict[str, Any] = {"messages": [HumanMessage(content=request.message)]}
        yield {"event": "thread", "thread_id": thread_id}
        async for event in graph.astream_events(initial, config=config, version="v2"):
            yield _shape_event(cast(dict[str, Any], event))
        if _is_interrupted(graph, config):
            yield {"event": "interrupt", "thread_id": thread_id}

    def _resolve_hitl(self, override: bool | None) -> bool:
        if override is None:
            return self._settings.agent_human_in_the_loop
        return override

    def _config(self, thread_id: str) -> RunnableConfig:
        return RunnableConfig(
            configurable={"thread_id": thread_id},
            recursion_limit=self._settings.effective_langgraph_recursion_limit(),
        )

    def _snapshot_response(
        self,
        graph: CompiledStateGraph[Any, Any, Any, Any],
        thread_id: str,
        config: RunnableConfig,
    ) -> LangGraphAgentResponse:
        snapshot = graph.get_state(config)
        state = cast(LangGraphAgentState, snapshot.values)
        interrupted = bool(snapshot.next)
        usages = state.get("usages", [])
        steps = _assemble_steps(state, interrupted)
        return LangGraphAgentResponse(
            answer=state.get("final_answer", "") or "",
            steps=steps,
            total_usage=_sum_usage(usages),
            stop_reason=state.get("stop_reason") or ("interrupted" if interrupted else "end_turn"),
            thread_id=thread_id,
            interrupted=interrupted,
        )

    def _inject_refusal(
        self,
        graph: CompiledStateGraph[Any, Any, Any, Any],
        config: RunnableConfig,
    ) -> None:
        snapshot = graph.get_state(config)
        state = cast(LangGraphAgentState, snapshot.values)
        last = state["messages"][-1] if state.get("messages") else None
        if not isinstance(last, AIMessage):
            return
        refusals: list[BaseMessage] = []
        results: list[ToolResult] = []
        for raw_call in last.tool_calls:
            call_id = str(raw_call.get("id") or "")
            name = str(raw_call.get("name") or "")
            results.append(
                ToolResult(
                    tool_use_id=call_id,
                    name=name,
                    content="tool call rejected by human reviewer",
                    is_error=True,
                )
            )
            refusals.append(
                ToolMessage(
                    content="tool call rejected by human reviewer",
                    tool_call_id=call_id,
                    name=name,
                    status="error",
                )
            )
        graph.update_state(
            config,
            {
                "messages": refusals,
                "tool_results": [*state.get("tool_results", []), *results],
                "final_answer": "tool call rejected by human reviewer",
                "stop_reason": "human_rejected",
            },
            as_node="dispatch_tools",
        )


def _system_message() -> BaseMessage:
    from langchain_core.messages import SystemMessage

    return SystemMessage(content=SYSTEM_PROMPT)


def _should_continue(state: LangGraphAgentState) -> str:
    last = state["messages"][-1]
    if isinstance(last, AIMessage) and last.tool_calls:
        return "dispatch_tools"
    return "end"


def _to_token_usage(message: AIMessage) -> TokenUsage:
    meta: dict[str, Any] = dict(message.usage_metadata or {})
    details = cast(dict[str, Any], meta.get("input_token_details") or {})
    return TokenUsage(
        input_tokens=int(meta.get("input_tokens", 0) or 0),
        output_tokens=int(meta.get("output_tokens", 0) or 0),
        cache_read_input_tokens=int(details.get("cache_read", 0) or 0),
        cache_creation_input_tokens=int(details.get("cache_creation", 0) or 0),
        thinking_tokens=0,
    )


def _to_tool_calls(message: AIMessage) -> list[ToolCall]:
    calls: list[ToolCall] = []
    for raw in message.tool_calls:
        call_id = str(raw.get("id") or "")
        name = str(raw.get("name") or "")
        args_raw = raw.get("args") or {}
        args: dict[str, Any] = dict(args_raw) if isinstance(args_raw, dict) else {}
        calls.append(ToolCall(id=call_id, name=name, input=args))
    return calls


def _extract_text(message: AIMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    parts: list[str] = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text", "")))
        elif isinstance(block, str):
            parts.append(block)
    return "\n".join(parts)


def _stop_reason(message: AIMessage) -> str:
    meta = message.response_metadata or {}
    raw = meta.get("stop_reason")
    if isinstance(raw, str) and raw:
        return raw
    return "end_turn"


def _sum_usage(usages: list[TokenUsage]) -> TokenUsage:
    return TokenUsage(
        input_tokens=sum(u.input_tokens for u in usages),
        output_tokens=sum(u.output_tokens for u in usages),
        cache_read_input_tokens=sum(u.cache_read_input_tokens for u in usages),
        cache_creation_input_tokens=sum(u.cache_creation_input_tokens for u in usages),
        thinking_tokens=sum(u.thinking_tokens for u in usages),
    )


def _assemble_steps(state: LangGraphAgentState, interrupted: bool) -> list[AgentStep]:
    messages = state.get("messages", [])
    usages = state.get("usages", [])
    results_by_id: dict[str, ToolResult] = {r.tool_use_id: r for r in state.get("tool_results", [])}
    steps: list[AgentStep] = []
    ai_index = 0
    for message in messages:
        if not isinstance(message, AIMessage):
            continue
        text = _extract_text(message) or None
        calls = _to_tool_calls(message)
        # Pair each tool call with its result; pending calls (e.g. interrupted before
        # dispatch) yield an empty tool_results list rather than a synthetic one.
        results = [results_by_id[c.id] for c in calls if c.id in results_by_id]
        usage = usages[ai_index] if ai_index < len(usages) else _zero_usage()
        steps.append(
            AgentStep(
                assistant_text=text,
                tool_calls=calls,
                tool_results=results,
                usage=usage,
            )
        )
        ai_index += 1
    if interrupted and steps and not steps[-1].tool_results and steps[-1].tool_calls:
        # Drop the pending call list when interrupted: matches the raw-agent shape
        # where steps reflect completed turns only.
        steps[-1] = steps[-1].model_copy(update={"tool_results": []})
    return steps


def _zero_usage() -> TokenUsage:
    return TokenUsage(input_tokens=0, output_tokens=0)


def _shape_event(event: dict[str, Any]) -> dict[str, Any]:
    name = event.get("event", "")
    data = event.get("data", {})
    shaped: dict[str, Any] = {"event": name, "node": event.get("name")}
    if name == "on_chat_model_stream":
        chunk = data.get("chunk")
        text = getattr(chunk, "content", "") if chunk is not None else ""
        shaped["text"] = text if isinstance(text, str) else ""
    elif name == "on_tool_start":
        shaped["tool"] = event.get("name")
        shaped["input"] = data.get("input")
    elif name == "on_tool_end":
        shaped["tool"] = event.get("name")
        output = data.get("output")
        shaped["output"] = str(output) if output is not None else None
    return shaped


def _is_interrupted(graph: CompiledStateGraph[Any, Any, Any, Any], config: RunnableConfig) -> bool:
    snapshot = graph.get_state(config)
    return bool(snapshot.next)
