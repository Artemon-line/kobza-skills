# Contributing to handoff

Thank you for contributing! This repository provides a reusable, portable
[Agent Skill](https://docs.claude.com/en/docs/claude-code/skills) for parking
and resuming work.

## Development Workflow

1. **Fork or create a feature branch** from `main`:
   ```bash
   git checkout -b feature/my-change
   ```

2. **Skill Layout Requirements**:
   The skill lives under `skills/handoff/`:
   ```
   skills/handoff/
   ├── SKILL.md              # Frontmatter (name + description) + workflow
   ├── references/           # Deep-reference material loaded on demand
   └── find-workdir.sh       # Workspace locator script
   ```

3. **Writing `SKILL.md`**:
   - `name`: Kebab-case identifier matching the directory name.
   - `description`: Clear trigger conditions for when an agent should auto-trigger the skill.
   - Keep `SKILL.md` concise (< 3,000 tokens) to pass `skillsaw` linting. Move large templates and lookup tables into `references/`.
   - Keep the skill vendor-agnostic — no hardcoded personal paths or identity assumptions; use environment overrides (`CODE_DIR`) and runtime auth (`gh`).

4. **Linting and Verification**:
   Before committing, run `skillsaw` locally:
   ```bash
   pip install skillsaw
   skillsaw lint --strict
   ```
   CI runs the same check (plus gitleaks secret detection) on every push and PR.
   For shell changes, also run `bash -n <script>` and smoke-test both modes:
   ```bash
   ./skills/handoff/find-workdir.sh list
   ./skills/handoff/find-workdir.sh <SOME-TICKET-KEY>
   ```

5. **Git Commits & Sign-off**:
   All commits must include a `Signed-off-by` line matching your git `user.name` and `user.email`:
   ```bash
   git commit -s -m "Add my change"
   ```

6. **Open a Pull Request** against the `main` branch on GitHub.
