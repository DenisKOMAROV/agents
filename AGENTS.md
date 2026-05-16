# AGENTS.md

Single source of truth for any coding agent (Claude Code, Codex, Aider, etc.) working on this repo. Claude-Code-specific hints live in `CLAUDE.md`, which extends this file.

## Project

`agentic_rag` is a hands-on learning project that builds an agentic RAG system from scratch, one concept per phase. The current phase plan lives in `blueprints/00_initial_idea.md`. The code-agent workflow design lives in `blueprints/02_code_agent_workflow.md`.

**Pedagogy first.** Don't introduce frameworks or abstractions that hide mechanics unless the user asks. We want to *see* how the agent loop, retrieval, evaluation, etc. actually work before we wrap them.

## Stack

- Python 3.11, managed with **uv**
- **FastAPI** with strict layering: `api → service → repository → domain`
- **Pydantic v2** for all data that crosses layer boundaries
- **pydantic-settings** for configuration (`.env`-driven)
- **ruff** (format + lint), **mypy** (strict), **pytest**
- **Docker** + `docker-compose.yml` for services (Postgres/pgvector, Ollama, etc.)
- **Anthropic SDK** as the primary LLM client; **Ollama** for self-hosted models
- See `pyproject.toml` for the current dependency set.

## Layered architecture

```
src/agentic_rag/
  api/         # FastAPI routers — input validation, HTTP concerns ONLY
  service/     # business logic — orchestrates repositories and external clients
  repository/  # persistence boundary (DB, vector store, chat history) — no business logic
  domain/      # pure data models (Pydantic) + domain types — no I/O, no framework imports
```

Dependencies point inward: `api → service → repository → domain`. `domain` imports nothing from the other layers. `repository` imports `domain` only. `service` may import `repository` and `domain`. `api` may import `service` and `domain`.

## Coding rules (strict — the code-reviewer subagent will reject violations)

1. **Function length ≤ 150 lines.** If it grows longer, split it.
2. **No mocks unless the user explicitly requested them.** Integration tests use real services (containerised DBs, real Ollama). Prefer `pytest` fixtures over `unittest.mock`.
3. **Type hints on all public APIs** — module-level functions, service methods, repository methods, FastAPI handlers, Pydantic models.
4. **SRP — one responsibility per class.** Prefer composition over inheritance. Inheritance only for genuine "is-a" relationships.
5. **Pydantic models at every layer boundary** (`api ↔ service`, `service ↔ repository`). Don't pass raw dicts across boundaries.
6. **`# type: ignore` requires a `# reason: …` comment on the same line.** Same for `# noqa`.
7. **New public behaviour requires tests.** Service-level minimum; api-level when a new HTTP surface is added.
8. **No new top-level dependencies without naming them in the implementer's report**, with a one-line justification.
9. **No preemptive abstractions, frameworks, or design patterns.** Add them only when there is a concrete second caller or a repeated pattern. Three similar lines is better than a premature abstraction.
10. **Comments explain WHY, not WHAT.** Name things well so the *what* is obvious. Only comment when there is a hidden constraint, a workaround for a specific bug, or behaviour that would surprise a reader.
11. **No narrative comments** like `# added for the X flow`, `# used by Y`, `# removed Z`. Those belong in commit messages, not the code.
12. **No silent error swallowing.** Bare `except:` is forbidden. Catch specific exceptions. Re-raise or report — don't hide.

## The /ship pipeline (gated)

For non-trivial changes the user invokes `/ship "<task>"`, which runs four subagents in sequence:

1. `planner` — produces a stepwise plan with target files and acceptance criteria. **No code changes.**
2. **User reviews and explicitly approves the plan.** (gate)
3. `implementer` — executes the approved plan; obeys every rule in this file.
4. `task-reviewer` — checks the diff actually addresses the original task (gaps + scope creep).
5. `code-reviewer` — runs `ruff`, `mypy`, `pytest`, plus the rule checks above.
6. If either reviewer flags issues → implementer round 2 with the findings. Cap at 3 rounds.
7. Final report to the user. **No commits, no pushes** — the user reviews and commits.

For ad-hoc edits (typos, tiny tweaks) the main agent edits directly. `/ship` is for changes that touch behaviour.
