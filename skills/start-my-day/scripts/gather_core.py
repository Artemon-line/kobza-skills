#!/usr/bin/env python3
"""
Fast, token-efficient workspace gatherer for an agent-assisted daily workflow.
Extracts live context from Git repos, GitHub/GitLab, and optional HANDOFF.md files.

Paths and personal exclusions are configured via config.toml (see
config.example.toml); code_dir defaults to ~/code, and notes_dir is
optional — notes flows degrade gracefully until configured.
"""

import os
import sys
import subprocess
import json
import datetime
import re
import tomllib
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Set, Any

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_DIR = os.path.dirname(_SCRIPT_DIR)
# config.toml may live in the repo root (next to config.example.toml) or in scripts/
_CONFIG_PATHS = [
    os.path.join(_REPO_DIR, 'config.toml'),
    os.path.join(_SCRIPT_DIR, 'config.toml'),
]


def _load_config() -> Dict[str, Any]:
    for path in _CONFIG_PATHS:
        try:
            with open(path, 'rb') as f:
                return tomllib.load(f)
        except FileNotFoundError:
            continue
    return {}


_CFG = _load_config()
CODE_DIR = os.path.expanduser(_CFG.get('code_dir', '~/code'))
_notes_dir = _CFG.get('notes_dir')
NOTES_DIR = os.path.expanduser(_notes_dir) if _notes_dir else None
IGNORED_GITHUB_REPOS = set(_CFG.get('ignored_github_repos', []))
JIRA_BASE_URL = (_CFG.get('jira_base_url') or '').rstrip('/')

TICKET_REGEX = re.compile(r'\b([A-Z]{2,10}-[0-9]{1,6})\b')
BLACKLIST_PREFIXES = {
    'CVE', 'PR', 'ISSUE', 'IMAGE', 'WHEEL', 'BACKPORT', 'STEP', 'TO', 'SHA', 
    'REV', 'RUN', 'SIZE', 'DOCS', 'FEAT', 'FIX', 'CHORE', 'TEST', 'CI', 'DEPS', 
    'BUILD', 'REFACTOR', 'STYLE', 'PERF', 'STACK', 'STRATEGY', 'HTTP', 'HTTPS',
    'RUSTSEC', 'GLSA', 'GHSA'
}

def clean_tickets(raw_tickets: Set[str]) -> List[str]:
    valid = set()
    for t in raw_tickets:
        t_clean = t.strip().upper()
        if '-' in t_clean:
            prefix, num = t_clean.split('-', 1)
            if prefix not in BLACKLIST_PREFIXES and len(num) >= 2 and num.isdigit():
                valid.add(t_clean)
    return sorted(valid)

def get_git_repos() -> List[str]:
    repos = []
    for root, dirs, files in os.walk(CODE_DIR):
        if '.git' in dirs:
            dirs.remove('.git')
            if 'node_modules' in root or '.venv' in root or 'tmp/podman' in root:
                continue
            repos.append(root)
    return sorted(repos)

def get_git_authors(repo: str) -> List[str]:
    """Author patterns for a repo, resolved from git config (local overrides global).
    Never hardcode identities here."""
    authors = []
    for key in ('user.name', 'user.email'):
        try:
            val = subprocess.check_output(
                ['git', '-C', repo, 'config', '--get', key],
                stderr=subprocess.DEVNULL, text=True).strip()
            if val:
                authors.append(val)
        except Exception:
            pass
    return authors

def scan_git_activity(repos: List[str], days: int = 7, today_only: bool = False) -> Dict[str, Any]:
    # Explicit midnight suffix: git >=2.56 fills a bare --since=YYYY-MM-DD with
    # the *current* time-of-day, which silently drops same-day commits.
    since_base = datetime.datetime.now() if today_only else (datetime.datetime.now() - datetime.timedelta(days=days))
    since_date = since_base.strftime('%Y-%m-%d') + ' 00:00:00'
    active_repos = []
    commits_today = []
    all_tickets = set()

    for repo in repos:
        rel_path = repo.replace(os.path.expanduser('~'), '~')
        try:
            status = subprocess.check_output(['git', '-C', repo, 'status', '--porcelain'], stderr=subprocess.DEVNULL, text=True).strip()
            branch = subprocess.check_output(['git', '-C', repo, 'branch', '--show-current'], stderr=subprocess.DEVNULL, text=True).strip()
            
            # Extract tickets from branch name
            for t in TICKET_REGEX.findall(branch):
                all_tickets.add(t)

            # Get recent commits authored by the local git identity ONLY.
            # Never fall back to all-author logs: commits pulled into local
            # main from teammates/bots (renovate, other contributors) would
            # pollute dashboards and weekly summaries as fake "my work".
            authors = get_git_authors(repo)
            log_cmd = ['git', '-C', repo, 'log', f'--since={since_date}', '--oneline', '-n', '5']
            for a in authors:
                log_cmd.append(f'--author={a}')
            log = subprocess.check_output(log_cmd, stderr=subprocess.DEVNULL, text=True).strip()
            log_author = log

            # Extract tickets from commit messages
            if log:
                for t in TICKET_REGEX.findall(log):
                    all_tickets.add(t)

            if today_only and log_author:
                for line in log_author.splitlines():
                    commits_today.append(f"{rel_path} [{branch}]: {line}")

            if status or log_author or (branch and branch not in ('main', 'master', '')):
                dirty_files = [l[:60] for l in status.splitlines()[:2]] if status else []
                active_repos.append({
                    'repo': rel_path,
                    'branch': branch or '(detached)',
                    'dirty_count': len(status.splitlines()) if status else 0,
                    'dirty_summary': dirty_files,
                    'recent_commits': log.splitlines()[:2] if log else []
                })
        except Exception:
            pass

    return {
        'active_repos': active_repos,
        'commits_today': commits_today,
        'tickets': all_tickets
    }

def scan_github_activity() -> Dict[str, Any]:
    open_prs = []
    merged_prs = []
    reviews_requested = []
    assigned_issues = []
    tickets = set()

    # 1. Open author PRs
    try:
        out = subprocess.check_output(['gh', 'search', 'prs', '--author', '@me', '--state', 'open', '--limit', '15', '--json', 'repository,number,title,url,updatedAt,isDraft'], stderr=subprocess.DEVNULL, text=True)
        raw_open = json.loads(out)
        open_prs = [pr for pr in raw_open if pr.get('repository', {}).get('name') not in IGNORED_GITHUB_REPOS and pr.get('repository', {}).get('nameWithOwner') not in IGNORED_GITHUB_REPOS]
        for pr in open_prs:
            for t in TICKET_REGEX.findall(pr.get('title', '')):
                tickets.add(t)
    except Exception:
        pass

    # 2. Recently merged PRs (last 7 days)
    try:
        out = subprocess.check_output(['gh', 'search', 'prs', '--author', '@me', '--merged', '--state', 'closed', '--limit', '10', '--json', 'repository,number,title,url,updatedAt'], stderr=subprocess.DEVNULL, text=True)
        raw_merged = json.loads(out)
        merged_prs = [pr for pr in raw_merged if pr.get('repository', {}).get('name') not in IGNORED_GITHUB_REPOS and pr.get('repository', {}).get('nameWithOwner') not in IGNORED_GITHUB_REPOS]
        for pr in merged_prs:
            for t in TICKET_REGEX.findall(pr.get('title', '')):
                tickets.add(t)
    except Exception:
        pass

    # 3. Review requests
    try:
        out = subprocess.check_output(['gh', 'search', 'prs', '--review-requested', '@me', '--state', 'open', '--limit', '5', '--json', 'repository,number,title,url,updatedAt'], stderr=subprocess.DEVNULL, text=True)
        reviews_requested = [pr for pr in json.loads(out)
                             if pr.get('repository', {}).get('name') not in IGNORED_GITHUB_REPOS
                             and pr.get('repository', {}).get('nameWithOwner') not in IGNORED_GITHUB_REPOS]
        for pr in reviews_requested:
            for t in TICKET_REGEX.findall(pr.get('title', '')):
                tickets.add(t)
    except Exception:
        pass

    # 4. Assigned issues
    try:
        out = subprocess.check_output(['gh', 'search', 'issues', '--assignee', '@me', '--state', 'open', '--limit', '5', '--json', 'repository,number,title,url,updatedAt'], stderr=subprocess.DEVNULL, text=True)
        assigned_issues = [iss for iss in json.loads(out)
                           if iss.get('repository', {}).get('name') not in IGNORED_GITHUB_REPOS
                           and iss.get('repository', {}).get('nameWithOwner') not in IGNORED_GITHUB_REPOS]
        for iss in assigned_issues:
            for t in TICKET_REGEX.findall(iss.get('title', '')):
                tickets.add(t)
    except Exception:
        pass

    return {
        'open_prs': open_prs,
        'merged_prs': merged_prs,
        'reviews_requested': reviews_requested,
        'assigned_issues': assigned_issues,
        'tickets': tickets
    }

def get_gitlab_username(host: str) -> str:
    """GitLab username for a host, parsed from glab's own auth config (never hardcoded)."""
    try:
        out = subprocess.check_output(['glab', 'auth', 'status', '--hostname', host],
                                      stderr=subprocess.STDOUT, text=True)
        m = re.search(r'Logged in to \S+ as (\S+)', out)
        return m.group(1) if m else ''
    except Exception:
        return ''

def discover_gitlab_projects(repos: List[str]) -> Dict[str, Set[str]]:
    """Map gitlab host -> set of project paths, derived from local clone origin remotes."""
    projects: Dict[str, Set[str]] = {}
    for repo in repos:
        try:
            url = subprocess.check_output(['git', '-C', repo, 'remote', 'get-url', 'origin'],
                                          stderr=subprocess.DEVNULL, text=True).strip()
        except Exception:
            continue
        m = re.match(r'(?:git@|https?://)([^:/]+)[:/]([^/].*?)(?:\.git)?/?$', url)
        if not m or 'gitlab' not in m.group(1):
            continue
        projects.setdefault(m.group(1), set()).add(m.group(2))
    return projects

def scan_gitlab_activity(repos: List[str], days: int = 7) -> Dict[str, Any]:
    """Open & recently-merged MRs authored by the local glab identity, across all
    GitLab projects discovered from local clone remotes. Uses glab CLI with JSON output."""
    open_mrs, merged_mrs = [], []
    tickets = set()
    projects = discover_gitlab_projects(repos)
    if not projects:
        return {'open_mrs': open_mrs, 'merged_mrs': merged_mrs, 'tickets': tickets}

    since = (datetime.datetime.now() - datetime.timedelta(days=days)).strftime('%Y-%m-%dT%H:%M:%S')

    def _fetch(env: dict, base: List[str], extra: List[str]) -> List[dict]:
        try:
            out = subprocess.check_output(base + extra, env=env,
                                          stderr=subprocess.DEVNULL, text=True)
            return json.loads(out) if out.strip() else []
        except Exception:
            return []

    tasks = []
    for host in sorted(projects):
        username = get_gitlab_username(host)
        env = dict(os.environ, GITLAB_HOST=host)
        for project in sorted(projects[host]):
            # Skip personal namespaces (e.g. own account on gitlab.com) per skill rule 5
            if host == 'gitlab.com' and username and project.startswith(f'{username}/'):
                continue
            base = ['glab', 'mr', 'list', '-R', project, '--output', 'json']
            if username:
                base += ['--author', username]
            tasks.append((host, project, env, base))

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda t: (t[0], t[1], _fetch(t[2], t[3], []),
                                           _fetch(t[2], t[3], ['--merged'])), tasks))

    for host, project, open_list, merged_list in results:
        for mr, bucket in (([(m, open_mrs) for m in open_list] +
                            [(m, merged_mrs) for m in merged_list])):
            if bucket is merged_mrs and (mr.get('merged_at') or '') < since:
                continue
            entry = f"[{host}/{project}!{mr.get('iid', '?')}] {mr.get('title', '')} -> {mr.get('web_url', '')}"
            if entry not in bucket:
                bucket.append(entry)
            for t in TICKET_REGEX.findall(mr.get('title', '')):
                tickets.add(t)

    return {'open_mrs': open_mrs, 'merged_mrs': merged_mrs, 'tickets': tickets}

def scan_handoffs(days: int = 7) -> Dict[str, Any]:
    since_dt = datetime.datetime.now() - datetime.timedelta(days=days)
    handoffs = []
    tickets = set()

    for root, dirs, files in os.walk(CODE_DIR):
        if 'HANDOFF.md' in files and '.git' not in root and (not NOTES_DIR or os.path.realpath(root) != os.path.realpath(NOTES_DIR)):
            fpath = os.path.join(root, 'HANDOFF.md')
            try:
                mtime = datetime.datetime.fromtimestamp(os.path.getmtime(fpath))
                if mtime >= since_dt:
                    rel_dir = root.replace(os.path.expanduser('~'), '~')
                    lines = open(fpath, encoding='utf-8', errors='ignore').readlines()
                    status = ""
                    branch = ""
                    for l in lines[:15]:
                        if 'Status:' in l:
                            status = l.split('Status:', 1)[1].strip()
                        elif 'Branch:' in l:
                            branch = l.split('Branch:', 1)[1].strip()
                        for t in TICKET_REGEX.findall(l):
                            tickets.add(t)
                    handoffs.append({
                        'dir': rel_dir,
                        'mtime': mtime.strftime('%Y-%m-%d'),
                        'status': status[:100] if status else 'Active',
                        'branch': branch
                    })
            except Exception:
                pass
    return {
        'handoffs': handoffs,
        'tickets': tickets
    }

def get_daily_notes_slice(days: int = 7) -> str:
    if not NOTES_DIR:
        return "notes_dir not configured — copy config.example.toml to config.toml and set notes_dir."
    month_dt = datetime.datetime.now()
    month = month_dt.strftime('%Y-%m')
    notes_file = os.path.join(NOTES_DIR, f"{month}.md")
    
    # If current month file doesn't exist, check previous month
    if not os.path.exists(notes_file):
        prev_month = (month_dt.replace(day=1) - datetime.timedelta(days=1)).strftime('%Y-%m')
        notes_file = os.path.join(NOTES_DIR, f"{prev_month}.md")
        
    if not os.path.exists(notes_file):
        return "No recent notes file found."

    since_date = (datetime.datetime.now() - datetime.timedelta(days=days)).strftime('%Y-%m-%d')
    try:
        content = open(notes_file, encoding='utf-8').read()
        target = f"## {since_date}"
        if target in content:
            idx = content.find(target)
            return content[idx:idx+1500].strip()
        else:
            lines = content.splitlines()
            return "\n".join(lines[-30:]).strip()
    except Exception as e:
        return f"Error reading notes: {e}"

def run_start_my_day():
    print("=== START MY DAY DASHBOARD GATHER ===")
    
    repos = get_git_repos()
    git_data = scan_git_activity(repos, days=7)
    gh_data = scan_github_activity()
    gl_data = scan_gitlab_activity(repos, days=7)
    ho_data = scan_handoffs(days=7)

    all_tickets = clean_tickets(git_data['tickets'] | gh_data['tickets'] | gl_data['tickets'] | ho_data['tickets'])

    # 1. Uncommitted / Active Git Work
    print("\n--- 1. ACTIVE LOCAL GIT REPOSITORIES ---")
    dirty_repos = [r for r in git_data['active_repos'] if r['dirty_count'] > 0]
    if dirty_repos:
        print(f"Dirty / In-Progress Trees ({len(dirty_repos)}):")
        for r in dirty_repos[:6]:
            print(f"  • {r['repo']} [{r['branch']}] ({r['dirty_count']} uncommitted files)")
            if r['recent_commits']:
                print(f"    Commit: {r['recent_commits'][0]}")
    else:
        print("No uncommitted local git changes.")

    feature_repos = [r for r in git_data['active_repos'] if r['branch'] not in ('main', 'master', '(detached)') and r['dirty_count'] == 0]
    if feature_repos:
        print(f"\nActive Feature Branches ({len(feature_repos)}):")
        for r in feature_repos[:8]:
            c_str = f" - {r['recent_commits'][0]}" if r['recent_commits'] else ""
            print(f"  • {r['repo']} [{r['branch']}]{c_str}")

    # 2. GitHub & GitLab PRs/MRs
    print("\n--- 2. OPEN PULL REQUESTS & ISSUES ---")
    if gh_data['open_prs']:
        print("Open Authored PRs:")
        for pr in gh_data['open_prs']:
            draft = " (DRAFT)" if pr.get('isDraft') else ""
            print(f"  • [{pr['repository']['name']}#{pr['number']}] {pr['title']}{draft} -> {pr['url']}")
    else:
        print("No open authored GitHub PRs.")

    if gl_data['open_mrs']:
        print("\nOpen GitLab MRs (authored):")
        for mr in gl_data['open_mrs']:
            print(f"  • {mr}")

    if gl_data['merged_mrs']:
        print("\nRecently Merged GitLab MRs:")
        for mr in gl_data['merged_mrs'][:5]:
            print(f"  • {mr}")

    if gh_data['reviews_requested']:
        print("\nReview Requested On:")
        for pr in gh_data['reviews_requested'][:4]:
            print(f"  • [{pr['repository']['name']}#{pr['number']}] {pr['title']} -> {pr['url']}")

    if gh_data['assigned_issues']:
        print("\nAssigned GitHub Issues:")
        for iss in gh_data['assigned_issues']:
            print(f"  • [{iss['repository']['name']}#{iss['number']}] {iss['title']} -> {iss['url']}")

    # 3. Optional Recent Handoffs
    print("\n--- 3. RECENT HANDOFFS (IF AVAILABLE) ---")
    if ho_data['handoffs']:
        for h in ho_data['handoffs'][:5]:
            print(f"  • {h['dir']} [{h['mtime']}]: {h['status']}")
    else:
        print("No recently updated HANDOFF.md files (work tracked via Git/PRs).")

    # 4. Recent Daily Notes Context
    print("\n--- 4. RECENT DAILY NOTES CONTEXT ---")
    print(get_daily_notes_slice(days=5))

    # 5. Deduplicated Jira Keys for JQL Query
    print("\n--- 5. ACTIVE JIRA TICKET KEYS ---")
    if JIRA_BASE_URL:
        print(f"Jira Base URL: {JIRA_BASE_URL}")
    if all_tickets:
        print("Ticket Keys: " + ", ".join(all_tickets))
        print("JQL Query: key IN (" + ", ".join(all_tickets) + ") OR (assignee = currentUser() AND statusCategory != Done)")
    else:
        print("JQL Query: assignee = currentUser() AND statusCategory != Done ORDER BY updated DESC")

def run_current_status():
    print("=== CURRENT STATUS GATHER ===")
    repos = get_git_repos()
    git_data = scan_git_activity(repos, days=3)
    gh_data = scan_github_activity()
    gl_data = scan_gitlab_activity(repos, days=3)
    all_tickets = clean_tickets(git_data['tickets'] | gh_data['tickets'] | gl_data['tickets'])

    print("\n--- ACTIVE GIT WORKSPACE ---")
    dirty = [r for r in git_data['active_repos'] if r['dirty_count'] > 0]
    for r in dirty[:5]:
        print(f"  • DIRTY: {r['repo']} [{r['branch']}] ({r['dirty_count']} files)")

    print("\n--- OPEN PRs & REVIEWS ---")
    for pr in gh_data['open_prs'][:6]:
        print(f"  • {pr['title']} -> {pr['url']}")
    for mr in gl_data['open_mrs']:
        print(f"  • {mr}")

    print("\n--- ACTIVE TICKET KEYS ---")
    if all_tickets:
        print("Ticket Keys: " + ", ".join(all_tickets))
    else:
        print("No specific ticket keys found.")

def run_done_for_now():
    today_str = datetime.datetime.now().strftime('%Y-%m-%d')
    print(f"=== DONE FOR NOW SYNC ({today_str}) ===")

    repos = get_git_repos()
    git_data = scan_git_activity(repos, today_only=True)
    gh_data = scan_github_activity()
    ho_data = scan_handoffs(days=1)

    print("\n--- COMMITS AUTHORED TODAY ---")
    if git_data['commits_today']:
        for c in git_data['commits_today']:
            print(f"  • {c}")
    else:
        print("No commits recorded today across local repos.")

    print("\n--- UNCOMMITTED CHANGES REMAINING ---")
    dirty = [r for r in git_data['active_repos'] if r['dirty_count'] > 0]
    if dirty:
        for r in dirty:
            print(f"  • {r['repo']} [{r['branch']}]: {r['dirty_count']} uncommitted files")
    else:
        print("Working trees clean.")

    print("\n--- RECENT PRs / MRs ---")
    for pr in gh_data['open_prs'][:4]:
        print(f"  • Open PR: [{pr['repository']['name']}#{pr['number']}] {pr['title']} -> {pr['url']}")
    for pr in gh_data['merged_prs'][:3]:
        print(f"  • Merged PR: [{pr['repository']['name']}#{pr['number']}] {pr['title']} -> {pr['url']}")

    print("\n--- HANDOFFS UPDATED TODAY ---")
    if ho_data['handoffs']:
        for h in ho_data['handoffs']:
            print(f"  • {h['dir']}: {h['status']}")
    else:
        print("No HANDOFF.md updated today.")

def run_weekly_summary():
    today = datetime.datetime.now()
    monday = today - datetime.timedelta(days=today.weekday())
    friday = monday + datetime.timedelta(days=4)
    m_str = monday.strftime('%Y-%m-%d')
    f_str = friday.strftime('%Y-%m-%d')

    print(f"=== WEEKLY SUMMARY GATHER ({m_str} to {f_str}) ===")

    repos = get_git_repos()
    git_data = scan_git_activity(repos, days=7)
    gh_data = scan_github_activity()
    gl_data = scan_gitlab_activity(repos, days=7)

    all_tickets = set(git_data['tickets'] | gh_data['tickets'] | gl_data['tickets'])

    print("\n--- 1. COMMITS THIS WEEK ---")
    author_commits = []
    for r in git_data['active_repos']:
        if r['recent_commits']:
            for c in r['recent_commits']:
                author_commits.append(f"{r['repo']} [{r['branch']}]: {c}")
    if author_commits:
        for c in author_commits[:12]:
            print(f"  • {c}")
    else:
        print("  (No local commits recorded this week)")

    print("\n--- 2. MERGED & OPEN PRs THIS WEEK ---")
    if gh_data['merged_prs']:
        for pr in gh_data['merged_prs']:
            print(f"  • MERGED: [{pr['repository']['name']}#{pr['number']}] {pr['title']} -> {pr['url']}")
    if gh_data['open_prs']:
        for pr in gh_data['open_prs']:
            print(f"  • OPEN: [{pr['repository']['name']}#{pr['number']}] {pr['title']} -> {pr['url']}")
    if gl_data['merged_mrs']:
        for mr in gl_data['merged_mrs']:
            print(f"  • MERGED MR: {mr}")
    if gl_data['open_mrs']:
        for mr in gl_data['open_mrs']:
            print(f"  • OPEN MR: {mr}")

    print("\n--- 3. WEEKLY NOTES EXCERPT ---")
    if not NOTES_DIR:
        print("notes_dir not configured — copy config.example.toml to config.toml and set notes_dir.")
    else:
        month_file = os.path.join(NOTES_DIR, f"{today.strftime('%Y-%m')}.md")
        if os.path.exists(month_file):
            try:
                content = open(month_file, encoding='utf-8').read()
                # Extract sections for this week starting Monday or recent 7 days
                week_lines = []
                capturing = False
                for line in content.splitlines():
                    if line.startswith('## '):
                        date_str = line.replace('## ', '').strip()
                        if date_str >= m_str or date_str >= (today - datetime.timedelta(days=7)).strftime('%Y-%m-%d'):
                            capturing = True
                        else:
                            capturing = False
                    if capturing:
                        week_lines.append(line)
                        for t in TICKET_REGEX.findall(line):
                            all_tickets.add(t)
                if week_lines:
                    print("\n".join(week_lines[:40]).strip())
                else:
                    lines = content.splitlines()
                    print("\n".join(lines[-25:]).strip())
            except Exception as e:
                print(f"Error reading monthly notes: {e}")

    cleaned_tickets = clean_tickets(all_tickets)
    print("\n--- 4. ACTIVE JIRA TICKET KEYS FOR WEEKLY ROLLUP ---")
    if JIRA_BASE_URL:
        print(f"Jira Base URL: {JIRA_BASE_URL}")
    if cleaned_tickets:
        print("Ticket Keys: " + ", ".join(cleaned_tickets))
        print("JQL Query: key IN (" + ", ".join(cleaned_tickets) + ") OR (assignee = currentUser() AND updated >= -7d)")
    else:
        print("JQL Query: assignee = currentUser() AND updated >= -7d ORDER BY updated DESC")

def run_find_ticket(ticket: str):
    ticket_clean = ticket.strip().upper()
    print(f"=== FINDING CONTEXT FOR {ticket_clean} ===")
    
    # 1. Check Git branches / commits
    repos = get_git_repos()
    matched_repos = []
    for r in repos:
        rel = r.replace(os.path.expanduser('~'), '~')
        try:
            branch = subprocess.check_output(['git', '-C', r, 'branch', '--show-current'], stderr=subprocess.DEVNULL, text=True).strip()
            log = subprocess.check_output(['git', '-C', r, 'log', '-n', '5', '--oneline'], stderr=subprocess.DEVNULL, text=True).strip()
            if ticket_clean in branch.upper() or ticket_clean in log.upper():
                matched_repos.append((rel, branch))
        except Exception:
            pass

    if matched_repos:
        print("\nGit Repositories / Branches:")
        for rel, br in matched_repos:
            print(f"  • {rel} [branch: {br}]")

    # 2. Check Directory names / Handoffs
    matched_dirs = []
    for root, dirs, files in os.walk(CODE_DIR):
        if ticket_clean in root.upper():
            matched_dirs.append(root.replace(os.path.expanduser('~'), '~'))
        elif 'HANDOFF.md' in files:
            fpath = os.path.join(root, 'HANDOFF.md')
            try:
                c = open(fpath, encoding='utf-8', errors='ignore').read()
                if ticket_clean in c.upper():
                    matched_dirs.append(root.replace(os.path.expanduser('~'), '~') + " (HANDOFF.md)")
            except Exception:
                pass

    if matched_dirs:
        print("\nDirectories / Handoffs:")
        for d in set(matched_dirs):
            print(f"  • {d}")

    # 3. Check GitHub PRs
    try:
        out = subprocess.check_output(['gh', 'search', 'prs', ticket_clean, '--author', '@me', '--limit', '5', '--json', 'repository,number,title,url,state'], stderr=subprocess.DEVNULL, text=True)
        prs = json.loads(out)
        if prs:
            print("\nGitHub Pull Requests:")
            for pr in prs:
                print(f"  • [{pr['repository']['name']}#{pr['number']}] {pr['title']} ({pr['state']}) -> {pr['url']}")
    except Exception:
        pass

def main(argv: List[str] = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    mode = argv[0] if argv else 'start-my-day'
    if mode == 'start-my-day':
        run_start_my_day()
    elif mode == 'current-status':
        run_current_status()
    elif mode == 'done-for-now':
        run_done_for_now()
    elif mode == 'weekly-summary':
        run_weekly_summary()
    elif mode == 'find-ticket':
        ticket_arg = argv[1] if len(argv) > 1 else ''
        run_find_ticket(ticket_arg)
    else:
        print(f"Unknown mode: {mode}")
        sys.exit(1)


if __name__ == '__main__':
    main()
