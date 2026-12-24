# CLI Verification Patterns (gh / glab)

For ANY verification beyond the gather scripts, use the authenticated CLI tools in
bash — never GitHub MCP tools or `webfetch`.

## GitHub (`gh`)

```bash
# Compact PR info
gh pr view 123 --repo org/repo --json state,author,reviewDecision,mergeable

# Search PRs / issues
gh search prs --author @me --state open --limit 15 --json repository,number,title,url

# Raw API with jq filtering
gh api repos/org/repo/pulls/123 --jq '{title: .title, author: .user.login, state: .state}'
```

## GitLab (`glab`)

Works for gitlab.com and any self-hosted instance. Set `GITLAB_HOST` when targeting
a non-default host; usernames per host come from `glab auth status --hostname <host>`:

```bash
GITLAB_HOST=gitlab.example.com glab mr list -R group/project --output json --jq '.[] | {iid, title, web_url}'

GITLAB_HOST=gitlab.example.com glab mr view 57 -R group/project

GITLAB_HOST=gitlab.example.com glab api projects/group%2Fproject/merge_requests?state=merged
```

## Verifying authorship before crediting work

Commits present on a local `main` branch may have been *pulled in* from other
authors (teammates, renovate/dependabot bots). Before listing any commit or merged
PR as the user's own work:

1. Prefer the author-filtered gather script output (it filters `git log` by the
   local `git config user.name` / `user.email`, per repo).
2. For PRs, confirm with `gh pr view N --repo org/repo --json author`.
3. When uncertain, verify the commit author directly:
   `git -C <repo> log -1 --format='%an <%ae>' <sha>`.

Never credit pulled-in work from other authors or bots.
