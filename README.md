# agent-daily-workflow

A self-contained daily workflow toolset for AI coding agents (Claude Code, OpenCode, and compatible skill systems).

It powers five conversational flows backed by deterministic gather scripts:

| Flow | Trigger phrases | What it does |
|---|---|---|
| Start My Day | "start my day", "morning" | Morning dashboard: dirty repos, feature branches, open PRs/MRs, Jira backlog |
| Current Status | "current status", "standup" | Live standup summary grouped by In Progress / Blocked / Queued |
| Done For Now | "done for now", "end of day" | End-of-day sync of commits & PRs into monthly notes (`YYYY-MM.md`) |
| Weekly Summary | "weekly summary" | Week rollup, authorship-verified, copied to clipboard |
| Pick Up / Park | "pick up TICKET", "park" | Provided by the companion [handoff](https://github.com/Artemon-line/handoff) skill |

Primary sources of truth are **local git repositories, GitHub/GitLab via `gh`/`glab` CLIs, and live Jira via the Atlassian MCP** — the scripts never hardcode identities; authorship is resolved from your local `git config` and `glab auth`.

## Prerequisites

- Python 3.11+ (uses `tomllib`)
- [`gh`](https://cli.github.com/) authenticated (`gh auth login`)
- [`glab`](https://gitlab.com/gitlab-org/cli) authenticated (optional, for GitLab MRs)
- Atlassian MCP server connected (optional, for live Jira status)
- A clipboard tool: `wl-copy` (Wayland), `xclip` (X11), or `pbcopy` (macOS)

## Install

Clone into your agent's skills directory:

```bash
git clone https://github.com/Artemon-line/agent-daily-workflow ~/.claude/skills/start-my-day
cp ~/.claude/skills/start-my-day/config.example.toml ~/.claude/skills/start-my-day/config.toml
```

Then edit `config.toml` for your environment.

## Configuration

`config.toml` (gitignored) — in the repo root (next to `config.example.toml`) or inside `scripts/`. See `config.example.toml`:

| Key | Default | Purpose |
|---|---|---|
| `code_dir` | `~/code` | Root scanned recursively for git repos |
| `notes_dir` | *(unset)* | Where monthly `YYYY-MM.md` notes live. Optional — notes flows skip gracefully with a setup hint until set |
| `ignored_github_repos` | `[]` | Repos excluded from dashboards/summaries |
| `jira_base_url` | *(unset)* | Printed by scripts so the agent builds plain Jira links |

All identities (git authors, GitHub `@me`, GitLab usernames, Jira `currentUser()`) are resolved from your authenticated tooling at runtime — nothing personal is hardcoded in this repo.

## How it works

The gather scripts (`scripts/*.sh` → `gather_core.py`) produce a compact, pre-filtered text summary in one shot, so the agent spends tokens on synthesis instead of crawling. The SKILL.md rules then instruct the agent to:

1. Always run the deterministic script first
2. Query Jira with minimal field mappings (no raw API dumps)
3. Verify authorship before crediting work (commits on `main` may be pulled in from teammates/bots)
4. Write plain full URLs for doc compatibility

## License

MIT
