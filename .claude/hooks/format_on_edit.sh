#!/usr/bin/env bash
# PostToolUse hook: format + autofix the file just edited.
# Silent on success. Fails open (never blocks the edit).
set -uo pipefail

input=$(cat)
file=$(printf '%s' "$input" | jq -r '.tool_input.file_path // empty' 2>/dev/null)

# Only act on .py files that exist
[[ -z "$file" || "$file" != *.py || ! -f "$file" ]] && exit 0

# Only act on files inside this project
PROJECT_ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
[[ "$file" == "$PROJECT_ROOT"/* ]] || exit 0

# Need uv to run ruff in the project env
command -v uv >/dev/null 2>&1 || exit 0

cd "$PROJECT_ROOT" || exit 0
uv run --quiet ruff format "$file" >/dev/null 2>&1 || true
uv run --quiet ruff check --fix "$file" >/dev/null 2>&1 || true

exit 0
