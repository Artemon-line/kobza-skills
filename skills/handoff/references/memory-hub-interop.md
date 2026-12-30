# Memory Hub Interop (Optional)

Deep reference for *optionally* layering the handoff skill on top of a
memory/knowledge hub exposed as an MCP server (for example `ai-memory-hub`).
This complements `HANDOFF.md`; it never replaces it. Skip everything here when
no memory hub is configured — the core park/resume flows are unchanged.

## Relationship

| | `HANDOFF.md` | Memory hub |
|---|---|---|
| Role | Canonical park marker | Broader recall layer |
| Scope | One repo/worktree | Cross-project, per-user |
| Detail | Full Done / Next / PRs | Pointer + one-line status |
| Dependency | File + git only | MCP server + auth |

`HANDOFF.md` stays the **source of truth** for "where is the work and what is
next." The memory hub is an *index/pointer* layer that makes the park
discoverable by semantic search and lets an agent pull a continuation packet.

## Anti-drift rule

Store the **full** state only in `HANDOFF.md`. In the memory hub store a short
pointer — repo path, branch, the one-line `Status`, and the `HANDOFF.md` path —
not a duplicate of Done/Next. Two full copies drift apart; a pointer does not.

## Optional park-time step

After writing `HANDOFF.md` (Park flow step 1), *if* a memory hub is reachable:

- Emit one memory entry tagged for handoff (e.g. set `metadata.handoff_at` plus
  a `handoff` tag) containing the repo path, branch, the one-line `Status`, and
  the `HANDOFF.md` path.
- Keep it to a pointer (see anti-drift rule); do not copy the full Done/Next.
- If the hub is unreachable or unconfigured, skip silently. Never hard-fail the
  park.

## Optional resume-time step

In the Pick Up flow, after `find-workdir.sh TICKET` locates the workdir and you
read `HANDOFF.md` plus `CLAUDE.md`/`AGENTS.md`, *if* a memory hub is reachable:

- Optionally query it for a continuation packet (e.g. `handoff_only=true` or
  `result_mode=handoff`) as **supplementary** context — recent decisions, linked
  facts, cross-repo history.
- `HANDOFF.md` remains the primary resume context; the packet only enriches it.

## Example implementation

`ai-memory-hub` is one example. Illustrative tool calls (names vary by server):

- Park: `memory_insert` — embed a `metadata` block (e.g. `handoff_at`,
  `summary` pointer) inside the conversation payload.
- Resume: `memory_ask` / `memory_search` with `handoff_only=true`, or
  `result_mode=handoff` for a cited continuation packet.

Any memory MCP with comparable tagging and recall works. Resolve the server URL,
auth, and project/workspace from runtime config — never hardcode them here.

## Graceful degradation

Every step above is optional. The absence of a memory hub must not change the
core "park → `HANDOFF.md` → pick up" behavior. Detect availability once per
session and skip the optional steps cleanly.