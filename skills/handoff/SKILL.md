---
name: handoff
description: Use when parking, saving, or resuming in-progress work — "park", "hand off", "save progress" writes a HANDOFF.md snapshot of the current repo's state; "pick up TICKET", "resume TICKET", "continue TICKET" locates the matching workspace and restores context; "list parked" shows recent HANDOFF.md files.
---

# Handoff Skill

Generic park/resume toolset for AI coding agents. Captures work-in-progress state into a `HANDOFF.md` file in the repository, and restores context when resuming later — across sessions, machines, or agents.

## 1. Park Flow ("park", "hand off", "save progress")

1. In the current repo or feature directory, save/update `HANDOFF.md` with:
   - `Updated: YYYY-MM-DD`
   - `Branch: <current branch>`
   - `Status: <one-line summary>`
   - `Done: <bullet points>`
   - `Next: <next actionable steps>`
   - `Active PRs: <URLs>`
2. Output confirmation of the saved `HANDOFF.md` path.

Guidelines:
- Get the branch with `git branch --show-current`; summarize `Done`/`Next` from the session's actual work, not generic filler.
- Keep `Status` to one line — it is what future dashboards will display.
- If a `HANDOFF.md` already exists, update it in place rather than creating a duplicate.
- Full field-by-field format reference: [references/handoff-format.md](references/handoff-format.md).
- Optional memory-hub layering (hub as pointer/index, never a replacement): [references/memory-hub-interop.md](references/memory-hub-interop.md).

## 2. Pick Up Flow ("pick up TICKET", "continue TICKET", "resume TICKET")

### Step 1: Locate Workdir & Context
Run bash command (path relative to this skill's directory):
```bash
<skill-dir>/find-workdir.sh TICKET
```
Override the scan root with `CODE_DIR` if the user's code lives elsewhere (default: `~/code`).

### Step 2: Present Workspace Context & Resume
- Display the git repo, branch name, directory path, and any active PRs or handoff notes.
- Read the project's `CLAUDE.md`/`AGENTS.md` if present, and the repo's `HANDOFF.md` for prior state.
- Resume work in that workspace.

## 3. List Parked Flow ("list parked", "parked work", "what's parked")

Run bash command:
```bash
<skill-dir>/find-workdir.sh list
```
Present each recently updated `HANDOFF.md` with its directory, last-updated date, status line, and branch.
