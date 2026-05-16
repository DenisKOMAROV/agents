# CLAUDE.md

@AGENTS.md

## Claude-Code-specific notes

### Subagents (`.claude/agents/`)

- `planner` — turns a task into a concrete plan with files, steps, acceptance criteria. Read-only.
- `implementer` — executes an approved plan; writes code; obeys every AGENTS.md rule.
- `task-reviewer` — checks the diff actually answers the original task (catches scope creep + gaps). Read-only.
- `code-reviewer` — runs `ruff`, `mypy`, `pytest`; reviews the diff against AGENTS.md. Read-only (it reports, does not fix).

### Slash command (`.claude/commands/`)

- `/ship "<task description>"` — runs the full gated pipeline. **Stops after the planner stage for explicit user approval.** Never commits or pushes.

### Hooks (`.claude/settings.json`)

- `PostToolUse` on `Edit | Write | MultiEdit` runs `ruff format` + `ruff check --fix` on the touched `.py` file. Silent on success; fails open (never blocks the edit).
- `mypy` and `pytest` are intentionally **not** in hooks — they run once per `/ship` cycle inside `code-reviewer`. Running them on every edit would be noisy.

### When to use `/ship` vs direct editing

- **Use `/ship`** for anything that changes behaviour, adds a feature, refactors, or touches more than one file in a coordinated way.
- **Edit directly** for typos, comment tweaks, single-line config changes, and exploratory questions where the user is iterating.

When in doubt, ask the user.
