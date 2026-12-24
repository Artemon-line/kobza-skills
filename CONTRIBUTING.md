# Contributing to agent-daily-workflow

Thank you for contributing! This repository provides reusable, portable
[Agent Skills](https://docs.claude.com/en/docs/claude-code/skills) for daily
developer workflow.

## Development Workflow

1. **Fork or create a feature branch** from `main`:
   ```bash
   git checkout -b feature/my-change
   ```

2. **Skill Layout Requirements**:
   Each skill must be placed under `skills/<skill-name>/`:
   ```
   skills/<skill-name>/
   ├── SKILL.md              # Frontmatter (name + description) + workflow
   ├── references/           # Optional deep-reference material loaded on demand
   └── scripts/              # Deterministic helper scripts (optional)
   ```

3. **Writing `SKILL.md`**:
   - `name`: Kebab-case identifier matching the directory name.
   - `description`: Clear trigger conditions for when an agent should auto-trigger the skill.
   - Keep `SKILL.md` concise (< 3,000 tokens) to pass `skillsaw` linting. Move large lookup tables and command examples into `references/`.
   - Keep skills vendor-agnostic — no hardcoded personal paths, cloud IDs, or identity assumptions; use `config.toml` and runtime auth resolution (`git config`, `gh auth`, `glab auth`, `getAccessibleAtlassianResources`).

4. **Never commit personal configuration or secrets**: `config.toml` is gitignored — only commit `config.example.toml` with placeholder values.

5. **Linting and Verification**:
   Before committing, run `skillsaw` locally to ensure code quality and token budgets pass:
   ```bash
   pip install skillsaw
   skillsaw lint --strict
   ```
   CI runs the same check (plus gitleaks secret detection) on every push and PR.

6. **Git Commits & Sign-off**:
   All commits must include a `Signed-off-by` line matching your git `user.name` and `user.email`:
   ```bash
   git commit -s -m "Add my change"
   ```

7. **Open a Pull Request** against the `main` branch on GitHub.
