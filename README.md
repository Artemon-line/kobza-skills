# handoff

A generic park/resume skill for AI coding agents (Claude Code, OpenCode, and compatible skill systems).

Captures work-in-progress state into a `HANDOFF.md` file inside the repository you're working in, and restores full context when you come back — across sessions, machines, or even different agents.

## Flows

| Trigger | What it does |
|---|---|
| "park", "hand off", "save progress" | Writes/updates `HANDOFF.md` with branch, status, done/next steps, active PRs |
| "pick up TICKET", "resume TICKET", "continue TICKET" | Locates the matching repo/branch/handoff/PR and resumes there |
| "list parked", "what's parked" | Lists all `HANDOFF.md` files updated in the last 7 days |

The bundled `find-workdir.sh` scans your code root (`~/code` by default, override with `CODE_DIR`) for:

1. Git repos whose branch names or recent commits mention the ticket key
2. Directories and `HANDOFF.md` files mentioning the ticket key
3. Your open GitHub PRs matching the key (via `gh`, if authenticated)

## Install

```bash
git clone https://github.com/Artemon-line/handoff ~/.claude/skills/handoff
chmod +x ~/.claude/skills/handoff/find-workdir.sh
```

## The HANDOFF.md format

```markdown
Updated: 2026-12-24
Branch: feature/PROJ-1234-fix-crash
Status: Fixing flaky test in retry logic
Done:
- Reproduced failure locally
- Added regression test
Next:
- Fix retry backoff calculation
- Open PR and request review
Active PRs: https://github.com/org/repo/pull/123
```

`Status` is kept to one line so dashboards (e.g. the companion [agent-daily-workflow](https://github.com/Artemon-line/agent-daily-workflow) skill) can display it compactly.

## Requirements

- `git`
- `gh` CLI authenticated (optional — only for the PR lookup step)
- Python 3 (only for formatting the `gh` PR output)

## License

MIT
