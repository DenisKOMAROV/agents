# Phase 3.5 — Raw agent vs LangGraph

This phase re-implements the Phase 3 agent on top of LangGraph and keeps the
raw stack byte-identical. The point is to feel, in concrete terms, what a
graph framework adds and costs over a hand-rolled `while` loop.

## LOC

Measured with `wc -l` after the LangGraph implementation landed. Numbers are
total file lines (blanks and comments included) — not "logical SLOC" — but
they are like-for-like because both stacks are formatted by the same ruff
profile.

| Stack | Files | LOC |
|---|---|---|
| Raw | `service/agent.py` | 139 |
| Raw | `service/anthropic_agent_client.py` | 29 |
| Raw | `api/routers/agent.py` | 42 |
| **Raw total** | | **210** |
| LangGraph | `service/langgraph_agent.py` | 358 |
| LangGraph | `api/routers/langgraph_agent.py` | 102 |
| **LangGraph total** | | **460** |

The LangGraph variant is ~2.2x larger. It does more (checkpointed threads,
HITL interrupt, event streaming over a graph), but the line-count delta is
not "free abstraction" — most of it is glue that translates between
LangChain `BaseMessage`s and our existing domain models.

## Graph topology

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	call_model(call_model)
	dispatch_tools(dispatch_tools)
	__end__([<p>__end__</p>]):::last
	__start__ --> call_model;
	call_model -. &nbsp;end&nbsp; .-> __end__;
	call_model -.-> dispatch_tools;
	dispatch_tools --> call_model;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

Two nodes, one conditional edge. The raw `while` loop in `service/agent.py`
expresses the same shape in ~20 lines — the value of the graph is what it
unlocks around the edges, not the topology itself.

## What checkpointing buys

`MemorySaver` keyed by `thread_id` is the biggest day-to-day win. With the
raw agent, resuming a run requires re-sending the entire conversation
history; with LangGraph the messages, accumulators, and pending tool calls
all live on the server keyed by `configurable.thread_id`. The HITL flow
falls out of this for free — `POST /agent/langgraph/resume` only needs the
`thread_id` and an approve/reject flag because the state is already there.

Caveat: `MemorySaver` is in-process. Two uvicorn workers cannot see each
other's threads, so HITL across a horizontally-scaled deployment requires a
shared checkpointer (e.g. `langgraph-checkpoint-postgres`). We deliberately
left this out of scope; the comparison doc records it as a motivating
friction point for the next phase.

## Interrupts: one flag vs hand-rolled gating

`compile(interrupt_before=["dispatch_tools"])` is one keyword argument. The
equivalent on the raw agent would mean wrapping `_dispatch_one`, persisting
"pending" tool calls somewhere, threading approval state through `run`, and
inventing a resume entry point. The framework earns its keep here: the
shape of "stop before X, persist, resume" is exactly what graphs are for.

## `astream_events` taxonomy

LangGraph emits typed events (`on_chat_model_stream`, `on_tool_start`,
`on_tool_end`, `on_chain_start`, etc.) for every node and the underlying
chat model in one stream. Building the same taxonomy on the raw agent means
either:

- threading explicit yields through every code path (noisy), or
- wrapping the Anthropic SDK's own streaming API and re-emitting (decent,
  but you only get model-level events — node-level lifecycle is on you).

The v2 event schema is the part most worth borrowing. It is also the
biggest version-drift surface; we pinned `langgraph>=0.2`,
`langchain-anthropic>=0.3` and asked the planner to track upgrades.

## Friction

**Dependencies.** `langgraph` pulls in `langchain-core`, which pulls in
`langsmith`, `tenacity`, `pydantic-core` constraints, and a bunch of
optional reflection helpers. The raw stack depends on `anthropic` only.

**Message model translation.** Our domain is `ToolCall` / `ToolResult` /
`AgentStep`. LangGraph wants `BaseMessage` subclasses (`AIMessage`,
`ToolMessage`, `HumanMessage`). The service spends real lines on
`_to_token_usage`, `_to_tool_calls`, `_extract_text`, `_assemble_steps` to
move between the two — work the raw agent simply does not have because it
speaks the Anthropic SDK types directly.

**The `recursion_limit` footgun.** LangGraph counts *node hops*, not loop
iterations. Two nodes per turn (`call_model` -> `dispatch_tools`) means a
recursion budget of `agent_max_iterations` would cap us at four real turns.
We surface this in settings as `agent_langgraph_recursion_limit` and
default it to `agent_max_iterations * 2` — but the fact that the default
has to be *computed* (and documented) is itself the lesson.

**Stack traces.** Raw agent failures land in `service/agent.py` directly.
LangGraph failures route through `Pregel` and `RunnableSequence` frames
before they reach our node body — readable, but noisier, and "find the
line that raised" is one extra `Caused by:` deeper.

**Tool surface.** `ChatAnthropic.bind_tools(...)` accepts our
`ToolRegistry.specs()` dicts directly — we did not have to rewrite any
tool as a LangChain `@tool` or `StructuredTool`. This was the single
biggest reason the port stayed manageable.

## Recommendation matrix

**Use the raw agent when…**

- You need to *teach* or *understand* the loop. The mechanics are right
  there in `for _ in range(self._max_iterations)`.
- The only persistence you need is "this request, this process".
- You want a minimal dependency footprint (one SDK).
- You want stack traces that point directly at your code.

**Use LangGraph when…**

- You need durable, thread-keyed conversation state (e.g. HITL approval,
  resumable long-running agents, multi-step workflows that survive
  restarts with a real checkpointer).
- You want a typed, rich event stream for free (`on_chat_model_stream`,
  `on_tool_start`, etc.) without writing the taxonomy yourself.
- You will plug in additional nodes (a planner, a critic, a router) where
  the graph topology actually expresses something the loop cannot.
- You are willing to budget the extra deps, the `BaseMessage`
  translation layer, and the `recursion_limit` footgun.

For this learning project the raw agent stays the reference implementation.
LangGraph is the studied alternative for the cases above.
