# 02 — Code-agent workflow (meta-layer)

This project doubles as practice in *using* coding agents well. This file documents the workflow set up around the repo. The rules themselves live in `AGENTS.md` (shared with every agent) and `CLAUDE.md` (Claude-Code-specific bits).

## Goals

1. Predictable pipeline from "user task" to "validated diff".
2. Strict, explicit rules — no guessing what good looks like.
3. Gated by the user where it matters (after planning).
4. Each stage runs in its own context — no bleed between thinking modes.
5. Tooling enforced; quality not left to vibes.

## The pipeline

```
user task
    │
    ▼
┌─────────┐
│ planner │  read-only: examines code, produces stepwise plan
└────┬────┘
     ▼
 [user gate]  approve / request changes
     ▼
┌────────────┐
│ implementer│  writes code per the approved plan; obeys AGENTS.md
└─────┬──────┘
      ▼
┌──────────────┐
│ task-reviewer│  diff vs original task — gaps? scope creep?
└─────┬────────┘
      ▼
┌──────────────┐
│ code-reviewer│  ruff + mypy + pytest + AGENTS.md rule checks
└─────┬────────┘
      ▼
 [pass?] ── no ──▶ back to implementer with findings (cap 3 rounds)
      │ yes
      ▼
 final report to user (user reviews diff, commits themselves)
```

## Why subagents (not skills) for the pipeline stages

Each stage benefits from a clean context:
- The `implementer` shouldn't see the reviewer's last-task notes.
- The `code-reviewer` shouldn't be biased by the planner's framing.
- The `planner` shouldn't see prior implementation debris.

Subagents run in independent contexts. Skills don't isolate context — they're additive instructions to the main agent. Wrong tool for stage handoffs.

We'll still use a Skill for the *RAG corpus* once Phase 4 is working — that's a reusable capability, not a pipeline stage.

## Why hooks are minimal

The only hook is `PostToolUse(Edit|Write|MultiEdit)` running `ruff format` + `ruff check --fix` on the touched `.py` file. Silent on success.

Why not also run `mypy` and `pytest` on every edit?
- Both are slow; both produce noise on partial implementations.
- They run once per `/ship` cycle inside `code-reviewer`, where the findings can be acted on with full context.
- A hook that fires on every edit during a multi-step implementation just spams stale errors.

## How to use it

- **`/ship "<task>"`** — full gated pipeline. Use for anything that changes behaviour.
- **Direct edits** — fine for typos, single-line tweaks, exploratory questions.

When in doubt, run `/ship`. The gate after planning is cheap.

## File map

```
AGENTS.md                       rules (any coding agent reads this)
CLAUDE.md                       @AGENTS.md + Claude-Code-specific hints
.claude/
  agents/
    planner.md                  planning subagent
    implementer.md              implementation subagent
    task-reviewer.md            task-fit review subagent
    code-reviewer.md            quality + tooling review subagent
  commands/
    ship.md                     /ship slash command
  hooks/
    format_on_edit.sh           ruff format + autofix on edit
  settings.json                 hook wiring
blueprints/
  00_initial_idea.md            current phase plan (locked v2)
  02_code_agent_workflow.md     this file
```

## Iterating on the workflow

Treat this meta-layer as part of the project, not infrastructure to leave alone. If a rule in `AGENTS.md` keeps being violated for a good reason, the rule is wrong — update it. If a stage produces too much noise, tighten its prompt. Keep the workflow itself in the same review loop.
