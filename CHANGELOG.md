# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- **Consolidated**: the former `handoff` standalone repo is merged into this collection (full git history preserved) — `skills/handoff/` now lives alongside `skills/start-my-day/`, with cross-references rewritten as relative links.
- Repo renamed `agent-daily-workflow` → `kobza-skills` (Кобза — the kobzars' lute; skills are its strings). Briefly named `kovylo` mid-day, renamed again to avoid collision with kovelo.ai (an unrelated AI-gateway company).

## [handoff 1.1.0] - 2026-12-24 (absorbed)

### Changed
- Restructured to the standard skills-collection layout: skill moved to `skills/handoff/` with `references/handoff-format.md` for the full field-by-field format reference.

### Added
- Claude Code plugin marketplace manifest (`.claude-plugin/`) for `/plugin marketplace add` installs.
- GitHub Actions CI: `skillsaw lint --strict` (pinned) + gitleaks secret detection.
- `CHANGELOG.md`, `CONTRIBUTING.md`.

## [handoff 1.0.0] - 2026-12-24 (absorbed)

### Added
- Initial release: park / pick-up / list-parked flows.
- `find-workdir.sh` — locates a workspace by ticket key across git branches, commit messages, `HANDOFF.md` files, and `gh` PRs; `list` mode shows recently parked work.
- No hardcoded identities; scan root defaults to `~/code` and is overridable via `CODE_DIR`.

## [start-my-day 1.1.0] - 2026-12-24

### Changed
- Restructured to the standard skills-collection layout: skill moved to `skills/start-my-day/` with `references/` for on-demand deep material (Jira MCP integration, gh/glab verification patterns).
- Slimmed `SKILL.md` critical-rules section below token guidance.

### Added
- Claude Code plugin marketplace manifest (`.claude-plugin/`) for `/plugin marketplace add` installs.
- GitHub Actions CI: `skillsaw lint --strict` (pinned) + gitleaks secret detection.
- `CHANGELOG.md`, `CONTRIBUTING.md`.

## [1.0.1] - 2026-12-24

### Fixed
- `notes_dir` no longer defaults to a personal layout — optional, with graceful setup hints in the gather output.
- `config.toml` discovery now checks both the skill folder and `scripts/`.

## [1.0.0] - 2026-12-24

### Added
- Initial release: `start-my-day` skill + deterministic gather scripts (local git, GitHub, GitLab, Jira JQL).
- Config-driven personalization via gitignored `config.toml` (+ committed `config.example.toml`).
- No hardcoded identities: git authors from `git config`, GitLab usernames from `glab auth`, Jira cloudId resolved at runtime via `getAccessibleAtlassianResources`.
