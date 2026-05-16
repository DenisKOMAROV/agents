# 00 — Project plan (locked v2, 2026-05-16)

Phase plan for `agentic_rag`. Update this file when phase scope changes.

## Phase 0 — Skeleton & ground rules (no AI yet)

**Concept:** clean architecture, ops baseline.

- `uv` project deps, pinned Python 3.11.
- `ruff` + `mypy` (strict) + `pytest` configured.
- `src/agentic_rag/` layered as `api / service / repository / domain`.
- FastAPI app with `/health`.
- Config via `pydantic-settings` (`.env`-driven, secret hygiene from day one).
- `Dockerfile` + `docker-compose.yml` (API only for now).
- Pre-commit + a couple of pytest tests so we have a test runway from day one.

**Why first:** every later phase plugs into a clean shape.

---

## Phase 1 — First Anthropic call: chat

**Concept:** the LLM API protocol, system prompts, conversation history.

- `anthropic` SDK; `/chat` endpoint: single-turn → multi-turn with history persisted via `ChatRepository`.
- Discuss: Haiku/Sonnet/Opus trade-offs, `max_tokens`, temperature, system vs user role, **prompt caching** (introduce early — huge later).
- Stream responses (SSE). Important UX primitive.

---

## Phase 2 — Structured output & thinking

**Concept:** machine-readable output + visible reasoning.

- Structured output via **tool-use coercion** (cleaner than JSON-mode prompting). Pydantic schemas in `domain/`.
- Extended thinking (`thinking: enabled`) — when it helps, when it doesn't, how cost scales.
- A small "classifier" service that returns typed Pydantic objects.

---

## Phase 3 — Agent tools & the raw agent loop

**Concept:** the actual "agentic" bit, from scratch.

- Define 2–3 tools (e.g. `get_time`, `calculator`, `read_file`). Implement the agent loop ourselves — no framework. Most "agent magic" is ~50 lines.
- Tool error handling, max-iteration guard, observability (log every tool call + result).
- Parallel tool calls.

---

## Phase 3.5 — LangGraph re-implementation

**Concept:** what does a framework add over the raw loop?

- Re-implement the same Phase 3 agent in LangGraph: explicit state graph, conditional edges, checkpointing, streaming hooks, human-in-the-loop primitives.
- Side-by-side comparison: lines of code, observability, debuggability, friction added.
- Per-phase decision after this: when to use raw, when to use LangGraph.

---

## Phase 4a — Ingestion pipeline

**Concept:** turn raw documents into searchable chunks.

- User will provide PDFs in `data/`. We will discuss VLM-based parsing for images at this point.
- Compare parsers: `pypdf` (fast, text-only) vs `pymupdf4llm` (good Markdown) vs `docling` (best VLM/image handling) vs `markitdown`. Pick one for now, justify.
- Chunking strategies: fixed-size, recursive, semantic, structure-aware (headings).
- Embedding model: small local (`bge-small-en` / `nomic-embed-text` via `sentence-transformers`) — zero cost during dev.
- `IngestionService` with a clean repository interface so we can swap vector stores in 4c.

---

## Phase 4b — Classic RAG (single store: pgvector)

**Concept:** naïve retrieve → augment → generate.

- Postgres + pgvector in `docker-compose.yml`. One Postgres serves chat history *and* vectors → fewer moving parts to start.
- `VectorStoreRepository` interface; first implementation: `PgVectorRepository`.
- `/ask` endpoint: retrieve top-k → stuff into prompt → answer with citations.
- Discuss: chunk overlap, top-k tuning, hybrid (BM25 + vector), reranking (cross-encoder).

---

## Phase 4c — Vector store comparison

**Concept:** when to use which store; what the abstraction buys us.

- Add `LanceDbRepository` (embedded, zero-ops, file-based — perfect local).
- Add `QdrantRepository` (dedicated server, production-grade, runs in Docker).
- Tiny benchmark: insert latency, query latency, memory, recall on the Phase 8 golden set.
- Discuss real-world picks: pgvector for "Postgres already", LanceDB for embedded/edge, Qdrant for scale + advanced filtering.

---

## Phase 5 — Self-hosted LLM

**Concept:** running your own model and where it actually fits.

- **Ollama** in Docker (easy on Apple Silicon) running Qwen 2.5 7B and/or Mistral 7B.
- Wrap behind an OpenAI-compatible client so swapping is one config change.
- Use cases we'll exercise: cheap classifier, the **judge** (Phase 7), bulk embedding, offline dev.

---

## Phase 6 — Agentic RAG

**Concept:** the model decides when, what, and how to retrieve.

- Replace `/ask` with an agent that has tools: `search_docs(query)`, `fetch_doc(id)`, `list_sources()`, maybe `expand_query(question)`.
- Multi-hop: agent issues several searches, refines, then answers.
- **Query rewriting**, **self-reflection** ("did I get enough context?"), citations in the response.
- Compare answers and cost vs Phase 4b on the same questions.

---

## Phase 7 — LLM as judge

**Concept:** a scalable evaluation primitive.

- `JudgeService` that scores answers on criteria (faithfulness, relevance, citation accuracy).
- Run the judge with the self-hosted model to keep eval cheap.
- Discuss: position bias, length bias, the "ladder" pattern (Haiku judges Haiku, Sonnet breaks ties), pairwise vs absolute scoring.

---

## Phase 8 — RAG evaluation

**Concept:** numbers, not vibes.

- Build a small golden set (10–30 Q/A pairs from our corpus).
- **RAGAS**: faithfulness, answer relevancy, context precision/recall.
- **DeepEval**: similar metrics + a pytest-friendly runner.
- Compare naïve RAG (4b) vs agentic RAG (6) numerically.
- Discuss: what each metric actually measures, what they miss, and where the LLM-judge can lie.

---

## Phase 9 — MCP

**Concept:** standardising how tools/data are exposed to any LLM client.

- Build an **MCP server** exposing our RAG (`search_docs`, `fetch_doc`) as MCP tools/resources.
- Connect it to Claude Code so you can chat with your corpus from your terminal.
- Optionally: consume an existing MCP server from inside our agent.

---

## Phase 10 — Polish (optional)

Observability (OpenTelemetry / Langfuse), cost tracking, a minimal UI (Streamlit or HTMX) if you want to demo it.

---

## Side artifacts we'll author along the way

- **`rag-corpus` Skill** (when Phase 4 is working) — same retrieval logic exposed as a Claude Code Skill. The point: feel the difference between Skills and Tools concretely.
- **AGENTS.md / CLAUDE.md / subagents** — already in place; see `02_code_agent_workflow.md`.
