# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- Restructured to the standard skills-collection layout: skill moved to `skills/handoff/` with `references/handoff-format.md` for the full field-by-field format reference.

### Added
- Claude Code plugin marketplace manifest (`.claude-plugin/`) for `/plugin marketplace add` installs.
- GitHub Actions CI: `skillsaw lint --strict` (pinned) + gitleaks secret detection.
- `CHANGELOG.md`, `CONTRIBUTING.md`.

## [1.0.0] - 2026-12-24

### Added
- Initial release: park / pick-up / list-parked flows.
- `find-workdir.sh` — locates a workspace by ticket key across git branches, commit messages, `HANDOFF.md` files, and `gh` PRs; `list` mode shows recently parked work.
- No hardcoded identities; scan root defaults to `~/code` and is overridable via `CODE_DIR`.
