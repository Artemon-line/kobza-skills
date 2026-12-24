---
name: start-my-day
description: Use when starting a work day, checking current status, or ending the day — "start my day" for a morning dashboard, "current status" for a live standup summary, "done for now" for end-of-day sync into daily notes, "weekly summary" for a week rollup.
---

# Start My Day Toolset & Skill

Self-contained daily workflow toolset for a morning dashboard, standup status, and daily notes sync.
Primary sources of truth: **Local Git Repositories, GitHub/GitLab PRs/MRs, and Live Jira Status**. `HANDOFF.md` files provide optional supplementary context (see the companion `handoff` skill for park/pick-up flows).

## Critical Rules & Token Budget (Target: ~20–35K Tokens Total)

1. **Deterministic Helper Scripts First:** ALWAYS run the deterministic gather script bundled with this skill (in the `scripts/` directory next to this SKILL.md) via bash before formatting output. Never run manual `gh search`, file crawls, or read raw notes when the script output is already present.
2. **Project Jira Responses (Never Return Raw API Objects):** In Code Mode (`execute`), resolve your Atlassian cloudId at runtime with `getAccessibleAtlassianResources` (never hardcode it), then call `tools.atlassian.searchJiraIssuesUsingJql` directly without calling `search({...})` tool discovery. Map the response to only essential fields before returning to avoid dumping 20k+ tokens of Jira metadata into conversation context:
   ```javascript
   const [cloudId] = (await tools.atlassian.getAccessibleAtlassianResources()).map(r => r.id);
   const res = await tools.atlassian.searchJiraIssuesUsingJql({
     cloudId,
     jql: "<JQL from script>",
     fields: ["summary", "status", "priority", "resolution"]
   });
   return res.issues.map(i => ({
     key: i.key,
     summary: i.fields.summary,
     status: i.fields.status?.name
   }));
   ```
3. **No Redundant File Reads:** The gather scripts already extract git commits, merged/open PRs, and recent daily notes. Do NOT re-read `HANDOFF.md` or large `YYYY-MM.md` files during summary generation.
4. **Use Plain Full URLs:** Always write out the full unshortened plain URL on each item (`<jira_base_url>/browse/KEY` from `config.toml`, `https://github.com/org/repo/pull/123`) so copy-pasting into docs preserves clickable links without broken markdown anchor syntax.
5. **Exclude Personal Projects:** Repositories listed in `ignored_github_repos` in `config.toml` are excluded from weekly summaries, standups, and daily notes.
6. **Concise & High-Impact Summary Format:** Keep summary bullets concise and scannable (1–2 lines per item). Avoid deep sub-bullet nesting and excessive implementation prose in weekly summaries.
7. **Clipboard Sync for Summaries:** When creating weekly rollups, pipe the finalized formatted markdown to the system clipboard (`wl-copy` on Wayland, `pbcopy` on macOS, `xclip -selection clipboard` on X11).
8. **CLI Tools for GitHub & GitLab (`gh` / `glab`):** For ANY verification beyond the gather scripts, ALWAYS use the authenticated CLI tools in bash — never GitHub MCP tools or `webfetch`:
   - **GitHub:** `gh pr view N --repo org/repo --json ...`, `gh search prs`, `gh api` (compact JSON via `--json` + `--jq`).
   - **GitLab:** `glab` CLI — e.g. `GITLAB_HOST=<host> glab mr list -R <group/project> --output json --jq '...'`, `glab mr view`, `glab api`. Set `GITLAB_HOST` when targeting a non-default host; usernames per host come from `glab auth status --hostname <host>`.
9. **Verify Authorship Before Crediting Work:** Commits present on a local `main` branch may have been *pulled in* from other authors (teammates, renovate/dependabot bots). Before listing any commit or merged PR as the user's own work in a summary or standup, confirm authorship (via the author-filtered gather script output, or `gh pr view --json author` for PRs).

---

## 1. Start My Day Flow ("start my day", "morning", "what's on my plate")

### Step 1: Run Gather Script
Run bash command (path relative to this skill's directory):
```bash
<skill-dir>/scripts/start-my-day-gather.sh
```

### Step 2: Fetch Live Jira Status
Take the JQL query printed by the script in `--- 5. ACTIVE JIRA TICKET KEYS ---` (or `assignee = currentUser() AND statusCategory != Done ORDER BY updated DESC`) and call `searchJiraIssuesUsingJql` with:
- `cloudId`: resolved at runtime via `getAccessibleAtlassianResources`
- `jql`: The JQL query string from script output
- `fields`: `["summary", "status", "priority", "resolution"]`

### Step 3: Present Morning Dashboard
Present a concise, structured dashboard:
1. **🔥 Active / In-Progress Work**
   - Repos with uncommitted changes or active feature branches
   - Associated open Jira tickets and open PRs
2. **👀 Open PRs & Reviews Pending**
   - Authored open PRs (with URLs & status)
   - PRs awaiting the user's review
   - Assigned GitHub issues
3. **📋 Jira Backlog & Assigned To-Do**
   - Assigned Jira tickets in "New" or "To Do"
4. **✅ Recently Completed / Merged Work**
   - Merged PRs / Closed Jira tickets

---

## 2. Current Status Flow ("current status", "standup", "status update")

### Step 1: Run Gather Script
Run bash command:
```bash
<skill-dir>/scripts/current-status-gather.sh
```

### Step 2: Fetch Live Jira Status
Search Jira using `searchJiraIssuesUsingJql` for the ticket keys found.

### Step 3: Present Standup Summary
Categorize into:
- **In Progress:** Active branches & uncommitted work with open Jira
- **Blocked / Needs Review:** PRs waiting for reviews or reviews requested
- **Queued / Next Up:** Assigned open tickets

---

## 3. Done For Now Flow ("done for now", "end of day", "sync")

### Step 1: Run Sync Gather Script
Run bash command:
```bash
<skill-dir>/scripts/done-for-now-sync.sh
```

### Step 2: Structure & Append Daily Notes
1. Create or read `<notes_dir>/YYYY-MM.md` (e.g. `2026-10.md`) — `notes_dir` comes from `config.toml` (required for this flow; configure it if the gather output shows it unset).
2. Format today's entry under `## YYYY-MM-DD`:
   - Group work by Jira Ticket / Feature area.
   - Include commit messages, PR links, and repository directory paths.
3. Append or update today's section in `<notes_dir>/YYYY-MM.md`.

---

## 4. Weekly Summary Flow ("weekly summary", "week rollup")

### Step 1: Run Weekly Summary Script
Run bash command:
```bash
<skill-dir>/scripts/weekly-summary-gather.sh
```

### Step 2: Synthesize & Copy to Clipboard
1. Verify authorship of any credited commit/PR with `gh` CLI if uncertain (see Critical Rule 9) — never credit pulled-in work from other authors or bots.
2. Group accomplishments into concise, scannable bullet points across categories appropriate to the user's actual work areas this week (use the script output as the source of truth; do not invent category names).
3. Always write the full plain text URL on each line for immediate doc compatibility.
4. Automatically pipe the finalized markdown summary to the system clipboard.

---

## Companion: Park / Pick Up Flows

Parking progress (`HANDOFF.md`) and resuming work by ticket key are provided by the separate **handoff** skill:
- "park", "hand off", "save progress" → write a `HANDOFF.md` snapshot in the current repo
- "pick up TICKET", "resume TICKET", "continue TICKET" → locate the workdir and restore context
