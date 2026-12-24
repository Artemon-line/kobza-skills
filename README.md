# handoff

[![lint](https://github.com/Artemon-line/handoff/actions/workflows/lint.yml/badge.svg)](https://github.com/Artemon-line/handoff/actions/workflows/lint.yml)

A generic park/resume [Agent Skill](https://docs.claude.com/en/docs/claude-code/skills) for AI coding agents (Claude Code, opencode, Gemini CLI, etc.).

Captures work-in-progress state into a `HANDOFF.md` file inside the repository you're working in, and restores full context when you come back — across sessions, machines, or even different agents.

## Skills

| Skill | What it does |
|-------|--------------|
| [`handoff`](skills/handoff/SKILL.md) | Park work into `HANDOFF.md`, resume by ticket key, list parked work |

## Skill layout

```
skills/handoff/
├── SKILL.md              # frontmatter (name + description) + the workflow
├── references/           # deep-reference material loaded on demand
└── find-workdir.sh       # workspace locator script
```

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

## Using a skill

### Plugin install (recommended, Claude Code)

This repo ships a Claude Code marketplace manifest (`.claude-plugin/`). In a Claude Code session:

```
/plugin marketplace add https://github.com/Artemon-line/handoff
/plugin install handoff@handoff
```

Update later with `/plugin update handoff@handoff`.

### Personal install (symlink)

Alternatively, symlink (or copy) the skill folder into your personal skills directory:

```bash
git clone https://github.com/Artemon-line/handoff.git
ln -s "$PWD/handoff/skills/handoff" ~/.claude/skills/handoff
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

`Status` is kept to one line so dashboards (e.g. the companion [agent-daily-workflow](https://github.com/Artemon-line/agent-daily-workflow) skill) can display it compactly. Full field guidelines: [references/handoff-format.md](skills/handoff/references/handoff-format.md).

## Requirements

- `git`
- `gh` CLI authenticated (optional — only for the PR lookup step)
- Python 3 (only for formatting the `gh` PR output)

## Contributing & Changelog

- [CONTRIBUTING.md](CONTRIBUTING.md) — skill layout requirements, linting, sign-off
- [CHANGELOG.md](CHANGELOG.md) — release history

## License

[MIT](LICENSE)
