#!/usr/bin/env bash
# Locate the workspace (git repo, branch, handoff notes, PRs) for a ticket key,
# or list recently updated HANDOFF.md files ("list" mode).
# Scan root defaults to ~/code; override with CODE_DIR.
set -euo pipefail

CODE_DIR="${CODE_DIR:-$HOME/code}"
TICKET="${1:-}"

if [ -z "$TICKET" ]; then
  echo "Usage: $0 <TICKET-KEY> | list"
  exit 1
fi

if [ ! -d "$CODE_DIR" ]; then
  echo "Code directory not found: $CODE_DIR (set CODE_DIR to override)"
  exit 1
fi

if [ "$TICKET" = "list" ]; then
  echo "=== PARKED WORK (HANDOFF.md updated in last 7 days) ==="
  found=0
  while IFS= read -r -d '' f; do
    dir="$(dirname "$f")"
    status="$(grep -m1 'Status:' "$f" 2>/dev/null | sed 's/.*Status:[[:space:]]*//' || true)"
    branch="$(grep -m1 'Branch:' "$f" 2>/dev/null | sed 's/.*Branch:[[:space:]]*//' || true)"
    updated="$(stat -c %y "$f" 2>/dev/null | cut -d' ' -f1)"
    echo "  • ${dir#$HOME/} [updated: ${updated:-?}, branch: ${branch:-?}]: ${status:-Active}"
    found=1
  done < <(find "$CODE_DIR" -name HANDOFF.md -mtime -7 -not -path '*/.git/*' -print0 2>/dev/null)
  [ "$found" -eq 0 ] && echo "  No HANDOFF.md files updated in the last 7 days."
  exit 0
fi

TICKET_UPPER="$(echo "$TICKET" | tr '[:lower:]' '[:upper:]')"
echo "=== FINDING CONTEXT FOR $TICKET_UPPER ==="

# 1. Git repos: matching branches / recent commits
matched_repos=()
while IFS= read -r -d '' g; do
  repo="$(dirname "$g")"
  branch="$(git -C "$repo" branch --show-current 2>/dev/null || true)"
  log="$(git -C "$repo" log -n 5 --oneline 2>/dev/null || true)"
  if echo "$branch $log" | grep -qi "$TICKET_UPPER"; then
    matched_repos+=("${repo#$HOME/} [branch: ${branch:-?}]")
  fi
done < <(find "$CODE_DIR" -maxdepth 4 -name .git -type d -not -path '*/node_modules/*' -not -path '*/.venv/*' -print0 2>/dev/null)

if [ "${#matched_repos[@]}" -gt 0 ]; then
  echo ""
  echo "Git Repositories / Branches:"
  printf '  • %s\n' "${matched_repos[@]}"
fi

# 2. Directory names and HANDOFF.md contents
matched_dirs=()
while IFS= read -r -d '' f; do
  dir="$(dirname "$f")"
  if echo "$dir" | grep -qi "$TICKET_UPPER"; then
    matched_dirs+=("${dir#$HOME/}")
  elif grep -qi "$TICKET_UPPER" "$f" 2>/dev/null; then
    matched_dirs+=("${dir#$HOME/} (HANDOFF.md)")
  fi
done < <(find "$CODE_DIR" -maxdepth 4 -name HANDOFF.md -not -path '*/.git/*' -print0 2>/dev/null)

if [ "${#matched_dirs[@]}" -gt 0 ]; then
  echo ""
  echo "Directories / Handoffs:"
  printf '  • %s\n' "${matched_dirs[@]}" | sort -u
fi

# 3. GitHub PRs (requires authenticated gh CLI)
if command -v gh >/dev/null 2>&1; then
  gh_out="$(gh search prs "$TICKET_UPPER" --author '@me' --limit 5 \
    --json repository,number,title,url,state 2>/dev/null || true)"
  if [ -n "$gh_out" ] && [ "$gh_out" != "[]" ]; then
    echo ""
    echo "GitHub Pull Requests:"
    echo "$gh_out" | python3 -c '
import json, sys
for pr in json.load(sys.stdin):
    print(f"  • [{pr[\"repository\"][\"name\"]}#{pr[\"number\"]}] {pr[\"title\"]} ({pr[\"state\"]}) -> {pr[\"url\"]}")
'
  fi
fi
