# Phase 3.5 — LangGraph re-implementation of the raw agent

The Phase 3 agent now has a side-by-side LangGraph implementation behind new endpoints. A `LangGraphAgentService` wraps a two-node `StateGraph` (`call_model`, `dispatch_tools`) that reuses the existing `ToolRegistry` directly via `bind_tools(registry.specs())` — no `@tool` rewrites of the tool implementations. `MemorySaver` checkpointing is keyed by `thread_id`, an `interrupt_before=["dispatch_tools"]` flag enables a human-in-the-loop pause (off by default), and SSE streaming is exposed via `graph.astream_events(version="v2")`. The raw agent stack (`service/agent.py`, existing classes in `domain/agent.py`, `service/tools.py`, `POST /agent`) is byte-identical to `main`, so the two backends are A/B-comparable via curl.

## Files touched

- `src/agentic_rag/service/langgraph_agent.py` — new (graph, nodes, run/stream/resume).
- `src/agentic_rag/api/routers/langgraph_agent.py` — new (`POST /agent/langgraph`, `GET /agent/langgraph/stream`, `POST /agent/langgraph/resume`).
- `src/agentic_rag/api/app.py` — register the new router; raw `agent.router` left alone.
- `src/agentic_rag/domain/agent.py` — appended `LangGraphAgentRequest`, `LangGraphResumeRequest`, `LangGraphAgentResponse`. Existing classes untouched.
- `src/agentic_rag/domain/settings.py` — added `agent_human_in_the_loop`, `agent_langgraph_recursion_limit`, `effective_langgraph_recursion_limit()`.
- `tests/integration/__init__.py` — new empty package marker.
- `tests/integration/test_langgraph_agent.py` — three live integration tests.
- `blueprints/phase_3_5_comparison.md` — LOC table, Mermaid graph, debuggability/friction notes, recommendation matrix.
- `pyproject.toml` + `uv.lock` — `langgraph>=0.2`, `langchain-anthropic>=0.3` already pinned/locked.

## New dependencies

- `langgraph>=0.2` — graph runtime under evaluation (StateGraph, MemorySaver, interrupts, astream_events).
- `langchain-anthropic>=0.3` — `ChatAnthropic` wrapper; LangGraph nodes speak LangChain `BaseMessage`s rather than raw Anthropic SDK blocks. Surfaced as a Phase 3.5-specific cost in the comparison doc.

## Tests added

- `tests/integration/test_langgraph_agent.py::test_langgraph_matches_raw_on_calculator` — both backends answer `"What is 17*23?"` with `"391"` and invoke the `calculator` tool.
- `tests/integration/test_langgraph_agent.py::test_langgraph_endpoint_round_trip` — `POST /agent/langgraph` HTTP contract: `answer`, `steps`, `stop_reason`, `thread_id` present.
- `tests/integration/test_langgraph_agent.py::test_langgraph_hitl_interrupt_and_resume` — first POST with `human_in_the_loop=True` returns `interrupted=True`; `POST /agent/langgraph/resume` with `approve=true` completes the run.

All three tests skip cleanly when `ANTHROPIC_API_KEY` is unset (no mocks per AGENTS.md Rule 2).

## Reviewer verdicts

- **task-reviewer:** PASS. No scope creep, no gaps. Locked files (`service/agent.py`, existing classes in `domain/agent.py`, `service/tools.py`, `POST /agent`) confirmed byte-identical to `main` HEAD via `git diff`.
- **code-reviewer:** PASS. `ruff format` clean, `ruff check` clean, `mypy --strict` clean (46 source files), `pytest -q` 33/33. No blocking AGENTS.md violations.

Non-blocking suggestions from the code-reviewer (not addressed in this round; pick up if/when the surface grows):

- `api/routers/langgraph_agent.py:29` — module-level `dict[int, LangGraphAgentService]` keyed by `id(settings)` has an `id()`-reuse sharp edge if the cached `Settings` is GC'd. Pragmatic for now; consider a lazy module-level singleton off `get_settings()` if multiple Settings instances ever appear.
- `service/langgraph_agent.py:237` — `_system_message` does a function-local `from langchain_core.messages import SystemMessage`; move to the top-level imports.
- `service/langgraph_agent.py:59` — `dict[bool, CompiledStateGraph]` cache could be two named attributes for readability.
- `service/langgraph_agent.py:193-233` — `_inject_refusal` silently returns when the last message is not an `AIMessage`; add a one-line WHY comment so it doesn't read as silent error swallowing.
- `tests/integration/test_langgraph_agent.py:17` — `Settings()` evaluated at import time; wrap in `try/except` so a missing env raises a skip rather than a collection error.

## Skipped / open

- Plan step 9 (one-line "See phase_3_5_comparison.md" pointer in `blueprints/00_initial_idea.md` under the existing Phase 3.5 section) was skipped — the implementer's `Edit` was rejected by the permission prompt. The Phase 3.5 section is already present in that file (lines 51–58); the comparison doc lives at `blueprints/phase_3_5_comparison.md` and can be linked manually.
- One deviation from the plan: planner specified `functools.lru_cache` for the service cache, but `Settings` (Pydantic `BaseSettings`) is not hashable, so the implementer used a module-level `dict[int, LangGraphAgentService]` keyed by `id(settings)`. Same caching semantics; flagged above as a non-blocking sharp edge.
- Per user decision, no automated SSE streaming test — `GET /agent/langgraph/stream` is exercised via manual curl, same pattern as `/chat`'s streaming endpoint.
- Per user decision, the single-worker constraint of in-process `MemorySaver` (two Uvicorn workers would not share state) is documented in the comparison doc as the motivating friction for a Postgres checkpointer — out of scope for Phase 3.5.

Nothing is committed or pushed. Review the diff and commit when ready.
