# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- Restructured to the standard skills-collection layout: skill moved to `skills/start-my-day/` with `references/` for deep material (Jira MCP integration, gh/glab verification patterns) loaded on demand.
- Slimmed `SKILL.md` critical-rules section; details moved to `references/`.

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
