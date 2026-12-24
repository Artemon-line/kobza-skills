# HANDOFF.md Format Reference

Deep reference for the `HANDOFF.md` snapshot written by the Park flow and read by
the Pick Up / List Parked flows.

## Template

```markdown
Updated: YYYY-MM-DD
Branch: <current branch>
Status: <one-line summary>
Done:
- <completed work>
Next:
- <next actionable steps>
Active PRs: <URLs>
```

## Field guidelines

- **Updated** — ISO date (`YYYY-MM-DD`). The List Parked flow sorts and filters by file mtime, but the header date is what agents read.
- **Branch** — output of `git branch --show-current`. Use `(detached)` or `n/a` if there is no branch (e.g. work on a remote machine).
- **Status** — exactly one line. Dashboards (e.g. the companion `start-my-day` skill) display it compactly; keep it under ~100 chars and front-load the most important state.
- **Done** — bullets of what was actually completed this session, with concrete references (commit SHAs, PR links, ticket keys) — not generic filler.
- **Next** — the immediately actionable steps, ordered. Include the exact command, file, or ticket that unblocks each step.
- **Active PRs** — full plain URLs, one per line, so copy-paste keeps them clickable.

## Conventions

- Update an existing `HANDOFF.md` in place — never create `HANDOFF2.md` or per-day copies.
- The file lives in the repo/workdir root so the next session (or a teammate) finds it with the working tree.
- A `HANDOFF.md` in your notes directory (if any) is typically the *global* cross-repo handoff — park repo-specific work in the repo, not there.
- Scan tools ignore `HANDOFF.md` inside `.git/` directories; keep the file at the workdir root.
