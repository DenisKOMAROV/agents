---
description: Run the gated planner → implementer → task-reviewer → code-reviewer pipeline for a coding task. Stops after the planner stage for user approval.
argument-hint: <task description>
---

You are orchestrating the `/ship` pipeline for the following task:

<task>
$ARGUMENTS
</task>

## Pipeline (gated — STOP for user approval after step 2)

1. **Invoke the `planner` subagent** via the Agent tool with `subagent_type: planner`. Pass it the task verbatim plus this directive: *"Produce a plan per your output format. Do not write code."*

2. **Present the planner's plan to the user verbatim** and ask: *"Approve this plan? (yes / no + changes)"*. **STOP and wait for explicit approval.** If the user requests changes, re-invoke the planner with their feedback. Do not proceed until the user clearly says approve.

3. **Invoke the `implementer` subagent** with the approved plan and the original task. Pass the full plan in the prompt.

4. **Invoke the `task-reviewer` subagent**, passing the original task verbatim plus the implementer's report.

5. **Invoke the `code-reviewer` subagent**. No extra input needed — it reads the diff and runs the tooling itself.

6. **If either reviewer returns NEEDS-CHANGES**, re-invoke the `implementer` with the combined findings. Then re-run both reviewers. Cap at **3 implementer rounds** — if still failing, stop and escalate to the user with a clear summary of what's blocking.

7. **Deliver the final summary** to the user:
   - One-paragraph "what was built"
   - Files touched
   - New deps (if any)
   - Tests added
   - Reviewer verdicts (task-reviewer / code-reviewer)
   - Anything skipped or open

## Hard rules

- **Do not commit.** Do not push. The user reviews the diff and commits themselves.
- **Do not skip the approval gate** in step 2, even for "obvious" tasks.
- **Do not invoke subagents in parallel.** Each stage feeds the next.
