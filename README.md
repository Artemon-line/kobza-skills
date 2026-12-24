# kobza-skills

[![lint](https://github.com/Artemon-line/kobza-skills/actions/workflows/lint.yml/badge.svg)](https://github.com/Artemon-line/kobza-skills/actions/workflows/lint.yml)

> **Кобза** (*kobza*) — the lute of the Ukrainian kobzars, the wandering bards who carried the dumas from town to town. Every skill in this repo is a string on that kobza; your daily workflow is the song.

A collection of reusable [Agent Skills](https://docs.claude.com/en/docs/claude-code/skills). Each skill is a self-contained folder under `skills/` that any AI agent (Claude Code, opencode, Gemini CLI, etc.) can load.

## Skills

| Skill | What it does |
|-------|--------------|
| [`start-my-day`](skills/start-my-day/SKILL.md) | Morning dashboard, standup status, end-of-day notes sync, and weekly rollups — backed by deterministic gather scripts over local git repos, `gh`/`glab` CLIs, and live Jira via the Atlassian MCP. |
| [`handoff`](skills/handoff/SKILL.md) | Park work into a `HANDOFF.md` snapshot, resume by ticket key, list parked work. |

## Skill layout

Each skill follows the standard structure:

```
skills/<skill-name>/
├── SKILL.md              # frontmatter (name + description) + the workflow
├── references/           # optional deep-reference material loaded on demand
└── scripts/              # deterministic helper scripts (optional)
```

`SKILL.md` frontmatter:
- `name` — kebab-case identifier
- `description` — when to use it; this is what the agent matches against to auto-trigger the skill

## Using a skill

### Plugin install (recommended, Claude Code)

This repo ships a Claude Code marketplace manifest (`.claude-plugin/`), so it installs as a plugin — no cloning, no symlinks, and every skill in the repo comes with it. In a Claude Code session:

```
/plugin marketplace add https://github.com/Artemon-line/kobza-skills
/plugin install kobza-skills@kobza-skills
```

Update later with `/plugin update kobza-skills@kobza-skills`.

### Personal install (symlink)

Alternatively, symlink (or copy) a single skill folder into your personal skills directory:

```bash
git clone https://github.com/Artemon-line/kobza-skills.git
ln -s "$PWD/kobza-skills/skills/start-my-day" ~/.claude/skills/start-my-day
ln -s "$PWD/kobza-skills/skills/handoff"      ~/.claude/skills/handoff
```

Claude Code discovers them on next start; invoke by name or let them auto-trigger from their descriptions.

## Configuration (start-my-day)

`config.toml` (gitignored) — in the skill folder (next to `config.example.toml`) or inside `scripts/`. Copy the example and adjust:

```bash
cp skills/start-my-day/config.example.toml skills/start-my-day/config.toml
```

| Key | Default | Purpose |
|---|---|---|
| `code_dir` | `~/code` | Root scanned recursively for git repos |
| `notes_dir` | *(unset)* | Where monthly `YYYY-MM.md` notes live. Optional — notes flows skip gracefully with a setup hint until set |
| `ignored_github_repos` | `[]` | Repos excluded from dashboards/summaries |
| `jira_base_url` | *(unset)* | Printed by scripts so the agent builds plain Jira links |

All identities (git authors, GitHub `@me`, GitLab usernames, Jira `currentUser()`) are resolved from your authenticated tooling at runtime — nothing personal is hardcoded in this repo.

The `handoff` skill needs no configuration — it scans `~/code` by default, overridable via the `CODE_DIR` environment variable.

## Prerequisites

- Python 3.11+ (uses `tomllib`)
- [`gh`](https://cli.github.com/) authenticated (`gh auth login`)
- [`glab`](https://gitlab.com/gitlab-org/cli) authenticated (optional, for GitLab MRs)
- Atlassian MCP server connected (optional, for live Jira status)
- A clipboard tool: `wl-copy` (Wayland), `xclip` (X11), or `pbcopy` (macOS)

## How it works

The `start-my-day` gather scripts produce a compact, pre-filtered text summary in one shot, so the agent spends tokens on synthesis instead of crawling. The SKILL.md rules then instruct the agent to:

1. Always run the deterministic script first
2. Query Jira with minimal field mappings (no raw API dumps) — see [references/jira-integration.md](skills/start-my-day/references/jira-integration.md)
3. Verify authorship before crediting work (commits on `main` may be pulled in from teammates/bots) — see [references/cli-verification.md](skills/start-my-day/references/cli-verification.md)
4. Write plain full URLs for doc compatibility

The `handoff` skill writes a structured `HANDOFF.md` (branch, status, done/next, active PRs) that `start-my-day`'s dashboard surfaces as "recent handoffs" — see [references/handoff-format.md](skills/handoff/references/handoff-format.md).

## Contributing & Changelog

- [CONTRIBUTING.md](CONTRIBUTING.md) — skill layout requirements, linting, sign-off
- [CHANGELOG.md](CHANGELOG.md) — release history

## License

[MIT](LICENSE)
