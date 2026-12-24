"""Unit tests for skills/start-my-day/scripts/gather_core.py.

All gh/glab subprocess calls are mocked; git is exercised for real against
throwaway repos. Tests must pass on a machine with no config.toml and no
network (as in CI) — module constants are always monkeypatched explicitly.
"""

import datetime
import json
import os
import subprocess
import sys
import time

import gather_core
import pytest

SCRIPTS_DIR = os.path.dirname(os.path.abspath(gather_core.__file__))


# --------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------

class TestCleanTickets:
    def test_keeps_valid_ticket_keys(self):
        assert gather_core.clean_tickets({"PROJ-123", "rhaieng-4567"}) == \
            ["PROJ-123", "RHAIENG-4567"]

    def test_sorts_and_dedupes(self):
        assert gather_core.clean_tickets({"B-10", "A-10", "A-10"}) == \
            ["A-10", "B-10"]

    def test_drops_blacklisted_prefixes(self):
        assert gather_core.clean_tickets({"FIX-123", "CVE-2026-1", "CI-99"}) == []

    def test_drops_bad_numbers(self):
        assert gather_core.clean_tickets({"PROJ-1", "PROJ-abc", "PROJ-", "PROJ"}) == []

    def test_strips_whitespace(self):
        assert gather_core.clean_tickets({"  PROJ-123  "}) == ["PROJ-123"]


class TestTicketRegex:
    def test_matches_key_in_text(self):
        assert gather_core.TICKET_REGEX.findall("fix(PROJ-12): do thing") == ["PROJ-12"]

    def test_requires_uppercase_prefix(self):
        assert gather_core.TICKET_REGEX.findall("proj-12") == []


class TestLoadConfig:
    def test_returns_empty_when_no_config(self, tmp_path, monkeypatch):
        monkeypatch.setattr(gather_core, "_CONFIG_PATHS", [str(tmp_path / "missing.toml")])
        assert gather_core._load_config() == {}

    def test_loads_toml_values(self, tmp_path, monkeypatch):
        cfg = tmp_path / "config.toml"
        cfg.write_text('code_dir = "~/src"\nignored_github_repos = ["a", "b/c"]\n')
        monkeypatch.setattr(gather_core, "_CONFIG_PATHS", [str(cfg)])
        loaded = gather_core._load_config()
        assert loaded["code_dir"] == "~/src"
        assert loaded["ignored_github_repos"] == ["a", "b/c"]

    def test_falls_back_to_second_path(self, tmp_path, monkeypatch):
        cfg = tmp_path / "config.toml"
        cfg.write_text('code_dir = "~/src"\n')
        monkeypatch.setattr(gather_core, "_CONFIG_PATHS",
                            [str(tmp_path / "missing.toml"), str(cfg)])
        assert gather_core._load_config() == {"code_dir": "~/src"}


# --------------------------------------------------------------------------
# Git scanning (real throwaway repos)
# --------------------------------------------------------------------------

class TestGetGitRepos:
    def test_finds_repos_and_skips_noise(self, tmp_path, monkeypatch):
        (tmp_path / "proj" / ".git").mkdir(parents=True)
        (tmp_path / "noise" / "node_modules" / "dep" / ".git").mkdir(parents=True)
        (tmp_path / "plain").mkdir()
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))
        repos = gather_core.get_git_repos()
        assert repos == [str(tmp_path / "proj")]


class TestScanGitActivity:
    def test_active_repo_branch_and_tickets(self, tmp_path, monkeypatch, make_git_repo):
        repo, run = make_git_repo("repo", branch="feature/PROJ-123",
                                  commits=["feat: PROJ-123 initial"])
        (repo / "file.txt").write_text("dirty\n")
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))

        data = gather_core.scan_git_activity([str(repo)], days=7)
        assert data["tickets"] == {"PROJ-123"}
        entry = next(r for r in data["active_repos"] if r["repo"].endswith("repo"))
        assert entry["branch"] == "feature/PROJ-123"
        assert entry["dirty_count"] == 1
        assert any("PROJ-123" in c for c in entry["recent_commits"])

    def test_only_local_identity_commits_count(self, tmp_path, monkeypatch, make_git_repo):
        repo, _ = make_git_repo("repo", commits=["mine: PROJ-100"])
        # Commit authored by someone else — must not appear as "my work".
        (repo / "other.txt").write_text("x\n")
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=Other Dev",
                        "-c", "user.email=other@example.com",
                        "commit", "-q", "-m", "teammate: PROJ-200"], check=True)
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))

        data = gather_core.scan_git_activity([str(repo)], days=7)
        entry = next(r for r in data["active_repos"] if r["repo"].endswith("repo"))
        assert any("PROJ-100" in c for c in entry["recent_commits"])
        assert not any("PROJ-200" in c for c in entry["recent_commits"])

    def test_clean_main_repo_not_active(self, tmp_path, monkeypatch, make_git_repo):
        repo, _ = make_git_repo("repo")  # master, committed, clean
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))
        data = gather_core.scan_git_activity([str(repo)], days=7)
        assert data["active_repos"] == []

    def test_today_only_records_commit_lines(self, tmp_path, monkeypatch, make_git_repo):
        repo, _ = make_git_repo("repo", commits=["feat: PROJ-300"])
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))
        data = gather_core.scan_git_activity([str(repo)], today_only=True)
        assert len(data["commits_today"]) == 1
        assert "PROJ-300" in data["commits_today"][0]

    def test_broken_repo_is_skipped_not_raised(self, tmp_path, monkeypatch):
        bad = tmp_path / "bad"
        bad.mkdir()
        (bad / ".git").write_text("not a repo\n")  # git commands will fail
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))
        data = gather_core.scan_git_activity([str(bad)], days=7)
        assert data["active_repos"] == [] and data["tickets"] == set()


class TestScanHandoffs:
    def _write_handoff(self, path, status="Active", branch="main", tickets="PROJ-999"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"# HANDOFF\n\n**Branch:** {branch}\n**Status:** {status}\n\nWork on {tickets}.\n"
        )

    def test_finds_recent_handoff_with_metadata(self, tmp_path, monkeypatch):
        self._write_handoff(tmp_path / "projA" / "HANDOFF.md",
                             status="✅ In progress", branch="feature/PROJ-111")
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))
        monkeypatch.setattr(gather_core, "NOTES_DIR", None)
        data = gather_core.scan_handoffs(days=7)
        assert len(data["handoffs"]) == 1
        assert "PROJ-111" in data["handoffs"][0]["branch"]
        assert "In progress" in data["handoffs"][0]["status"]
        assert data["tickets"] == {"PROJ-111", "PROJ-999"}  # branch line + body text

    def test_stale_handoff_excluded(self, tmp_path, monkeypatch):
        f = tmp_path / "projA" / "HANDOFF.md"
        self._write_handoff(f)
        old = time.time() - 30 * 86400
        os.utime(f, (old, old))
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))
        monkeypatch.setattr(gather_core, "NOTES_DIR", None)
        assert gather_core.scan_handoffs(days=7)["handoffs"] == []

    def test_notes_dir_handoff_excluded(self, tmp_path, monkeypatch):
        notes = tmp_path / "notes"
        self._write_handoff(notes / "HANDOFF.md")
        self._write_handoff(tmp_path / "projA" / "HANDOFF.md")
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))
        monkeypatch.setattr(gather_core, "NOTES_DIR", str(notes))
        found = gather_core.scan_handoffs(days=7)["handoffs"]
        assert len(found) == 1
        assert "projA" in found[0]["dir"]


class TestDailyNotesSlice:
    def test_unconfigured_hint(self, monkeypatch):
        monkeypatch.setattr(gather_core, "NOTES_DIR", None)
        out = gather_core.get_daily_notes_slice(days=5)
        assert "notes_dir not configured" in out

    def test_today_section_slice(self, tmp_path, monkeypatch):
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        month = datetime.datetime.now().strftime("%Y-%m")
        (tmp_path / f"{month}.md").write_text(
            f"## {today}\nToday line one.\nToday line two.\n"
        )
        monkeypatch.setattr(gather_core, "NOTES_DIR", str(tmp_path))
        out = gather_core.get_daily_notes_slice(days=5)
        assert "Today line one." in out and "Today line two." in out

    def test_previous_month_fallback(self, tmp_path, monkeypatch):
        now = datetime.datetime.now()
        prev = (now.replace(day=1) - datetime.timedelta(days=1)).strftime("%Y-%m")
        (tmp_path / f"{prev}.md").write_text("## 2026-01-01\nold note\n")
        monkeypatch.setattr(gather_core, "NOTES_DIR", str(tmp_path))
        out = gather_core.get_daily_notes_slice(days=5)
        assert "old note" in out

    def test_no_notes_file(self, tmp_path, monkeypatch):
        monkeypatch.setattr(gather_core, "NOTES_DIR", str(tmp_path))
        assert gather_core.get_daily_notes_slice(days=5) == "No recent notes file found."


# --------------------------------------------------------------------------
# GitHub / GitLab scanning (mocked CLIs)
# --------------------------------------------------------------------------

OPEN_PREFIX = ("gh", "search", "prs", "--author", "@me", "--state", "open")
MERGED_PREFIX = ("gh", "search", "prs", "--author", "@me", "--merged")
REVIEW_PREFIX = ("gh", "search", "prs", "--review-requested", "@me")
ISSUES_PREFIX = ("gh", "search", "issues", "--assignee", "@me")


def _pr(name, number, title, owner="octocat", **extra):
    body = {"repository": {"name": name, "nameWithOwner": f"{owner}/{name}"},
            "number": number, "title": title, "url": f"https://x/{number}",
            "updatedAt": "2026-12-24T00:00:00Z"}
    body.update(extra)
    return body


class TestScanGithubActivity:
    def test_buckets_and_ticket_extraction(self, fake_check_output, monkeypatch):
        monkeypatch.setattr(gather_core, "IGNORED_GITHUB_REPOS", set())
        fake_check_output({
            OPEN_PREFIX: json.dumps([_pr("keep", 1, "feat: PROJ-10", isDraft=True)]),
            MERGED_PREFIX: json.dumps([_pr("keep", 2, "fix: PROJ-11")]),
            REVIEW_PREFIX: json.dumps([_pr("other", 3, "review PROJ-12")]),
            ISSUES_PREFIX: json.dumps([_pr("other", 4, "issue PROJ-13")]),
        })
        data = gather_core.scan_github_activity()
        assert [p["number"] for p in data["open_prs"]] == [1]
        assert [p["number"] for p in data["merged_prs"]] == [2]
        assert [p["number"] for p in data["reviews_requested"]] == [3]
        assert [p["number"] for p in data["assigned_issues"]] == [4]
        assert data["tickets"] == {"PROJ-10", "PROJ-11", "PROJ-12", "PROJ-13"}

    def test_ignored_repos_filtered_everywhere(self, fake_check_output, monkeypatch):
        """Regression: ignored_github_repos must also apply to review
        requests and assigned issues (kobza-skills b7ec143)."""
        monkeypatch.setattr(gather_core, "IGNORED_GITHUB_REPOS",
                            {"private-proj", "octocat/secret"})
        fake_check_output({
            OPEN_PREFIX: json.dumps([_pr("keep", 1, "keep open"),
                                     _pr("private-proj", 2, "drop name"),
                                     _pr("secret", 3, "drop owner/name")]),
            MERGED_PREFIX: json.dumps([_pr("private-proj", 4, "drop merged"),
                                       _pr("keep", 5, "keep merged")]),
            REVIEW_PREFIX: json.dumps([_pr("private-proj", 5, "drop review"),
                                       _pr("keep", 6, "keep review")]),
            ISSUES_PREFIX: json.dumps([_pr("secret", 7, "drop issue"),
                                       _pr("keep", 8, "keep issue")]),
        })
        data = gather_core.scan_github_activity()
        for bucket in ("open_prs", "merged_prs", "reviews_requested", "assigned_issues"):
            names = {p["repository"]["name"] for p in data[bucket]}
            assert names == {"keep"}, f"{bucket} not filtered: {names}"

    def test_gh_failure_fails_soft(self, fake_check_output, monkeypatch):
        monkeypatch.setattr(gather_core, "IGNORED_GITHUB_REPOS", set())

        def boom(*a, **k):
            raise FileNotFoundError("gh not installed")
        monkeypatch.setattr("gather_core.subprocess.check_output", boom)
        data = gather_core.scan_github_activity()
        assert data == {"open_prs": [], "merged_prs": [], "reviews_requested": [],
                        "assigned_issues": [], "tickets": set()}


class TestGitlabHelpers:
    def test_get_gitlab_username(self, fake_check_output):
        fake_check_output({
            ("glab", "auth", "status"):
                "glab: Logged in to gitlab.cee.redhat.com as alice (key: xyz)",
        })
        assert gather_core.get_gitlab_username("gitlab.cee.redhat.com") == "alice"

    def test_get_gitlab_username_unauthenticated(self, fake_check_output):
        fake_check_output({("glab", "auth", "status"): "glab: not logged in"})
        assert gather_core.get_gitlab_username("gitlab.com") == ""

    def test_discover_gitlab_projects(self, monkeypatch, tmp_path):
        remotes = {
            str(tmp_path / "a"): "git@gitlab.com:alice/proj.git",
            str(tmp_path / "b"): "https://gitlab.cee.redhat.com/group/sub/proj",
            str(tmp_path / "c"): "https://github.com/octocat/repo.git",
            str(tmp_path / "d"): "not-a-url",
        }
        monkeypatch.setattr("gather_core.subprocess.check_output",
                            lambda cmd, **kw: remotes[cmd[2]])
        projects = gather_core.discover_gitlab_projects(list(remotes))
        assert projects == {"gitlab.com": {"alice/proj"},
                            "gitlab.cee.redhat.com": {"group/sub/proj"}}

    def test_discover_skips_repo_without_remote(self, monkeypatch):
        def boom(cmd, **kw):
            raise subprocess.CalledProcessError(1, cmd)
        monkeypatch.setattr("gather_core.subprocess.check_output", boom)
        assert gather_core.discover_gitlab_projects(["/x"]) == {}


class TestScanGitlabActivity:
    def _install(self, monkeypatch, projects, username, mrs):
        monkeypatch.setattr(gather_core, "discover_gitlab_projects",
                            lambda repos: projects)
        monkeypatch.setattr(gather_core, "get_gitlab_username",
                            lambda host: username)

        def fake(cmd, *a, **kw):
            project = cmd[cmd.index("-R") + 1]
            merged = "--merged" in cmd
            return json.dumps(mrs.get((project, merged), []))
        monkeypatch.setattr("gather_core.subprocess.check_output", fake)

    def test_open_and_recent_merged_mrs(self, tmp_path, monkeypatch):
        now = datetime.datetime.now()
        recent = (now - datetime.timedelta(days=2)).isoformat()
        stale = (now - datetime.timedelta(days=30)).isoformat()
        mrs = {
            ("group/work", False): [{"iid": 1, "title": "PROJ-1 open", "web_url": "u1"}],
            ("group/work", True): [
                {"iid": 2, "title": "PROJ-2 recent", "merged_at": recent, "web_url": "u2"},
                {"iid": 3, "title": "PROJ-3 stale", "merged_at": stale, "web_url": "u3"},
            ],
        }
        self._install(monkeypatch, {"gitlab.example.com": {"group/work"}}, "alice", mrs)
        data = gather_core.scan_gitlab_activity([], days=7)
        assert len(data["open_mrs"]) == 1 and "!1" in data["open_mrs"][0]
        assert len(data["merged_mrs"]) == 1 and "PROJ-2" in data["merged_mrs"][0]
        assert data["tickets"] == {"PROJ-1", "PROJ-2"}

    def test_personal_gitlab_com_namespace_skipped(self, tmp_path, monkeypatch):
        def strict_fake(cmd, *a, **kw):
            project = cmd[cmd.index("-R") + 1]
            assert project != "alice/personal", "personal namespace must be skipped"
            return "[]"
        monkeypatch.setattr(gather_core, "discover_gitlab_projects",
                            lambda repos: {"gitlab.com": {"alice/personal", "alice/work"}})
        monkeypatch.setattr(gather_core, "get_gitlab_username", lambda host: "alice")
        monkeypatch.setattr("gather_core.subprocess.check_output", strict_fake)
        data = gather_core.scan_gitlab_activity([], days=7)
        assert data["open_mrs"] == [] and data["merged_mrs"] == []

    def test_no_projects_short_circuits(self, monkeypatch):
        monkeypatch.setattr(gather_core, "discover_gitlab_projects", lambda repos: {})
        data = gather_core.scan_gitlab_activity([], days=7)
        assert data == {"open_mrs": [], "merged_mrs": [], "tickets": set()}


# --------------------------------------------------------------------------
# Output modes (smoke tests with stubbed scans)
# --------------------------------------------------------------------------

def _stub_scans(monkeypatch, *, gh_tickets=(), gl_tickets=(), handoffs=()):
    git_data = {"active_repos": [], "commits_today": [], "tickets": set()}
    gh_data = {"open_prs": [], "merged_prs": [], "reviews_requested": [],
               "assigned_issues": [], "tickets": set(gh_tickets)}
    gl_data = {"open_mrs": [], "merged_mrs": [], "tickets": set(gl_tickets)}
    ho_data = {"handoffs": list(handoffs), "tickets": set()}
    monkeypatch.setattr(gather_core, "get_git_repos", lambda: [])
    monkeypatch.setattr(gather_core, "scan_git_activity",
                        lambda *a, **kw: git_data)
    monkeypatch.setattr(gather_core, "scan_github_activity", lambda: gh_data)
    monkeypatch.setattr(gather_core, "scan_gitlab_activity",
                        lambda *a, **kw: gl_data)
    monkeypatch.setattr(gather_core, "scan_handoffs",
                        lambda *a, **kw: ho_data)
    monkeypatch.setattr(gather_core, "get_daily_notes_slice",
                        lambda days: "notes slice")
    monkeypatch.setattr(gather_core, "NOTES_DIR", "/tmp")
    monkeypatch.setattr(gather_core, "JIRA_BASE_URL", "https://jira.example.com")
    return git_data, gh_data, gl_data, ho_data


class TestRunModes:
    def test_start_my_day_prints_sections_and_clean_jql(self, monkeypatch, capsys):
        _stub_scans(monkeypatch, gh_tickets={"PROJ-123", "FIX-999"})
        gather_core.run_start_my_day()
        out = capsys.readouterr().out
        assert "--- 1. ACTIVE LOCAL GIT REPOSITORIES ---" in out
        assert "--- 2. OPEN PULL REQUESTS & ISSUES ---" in out
        assert "--- 4. RECENT DAILY NOTES CONTEXT ---" in out
        assert "Jira Base URL: https://jira.example.com" in out
        assert "JQL Query: key IN (PROJ-123) OR (assignee = currentUser() AND statusCategory != Done)" in out
        assert "FIX-999" not in out  # blacklisted prefixes never reach JQL

    def test_start_my_day_no_tickets_jql(self, monkeypatch, capsys):
        _stub_scans(monkeypatch)
        gather_core.run_start_my_day()
        out = capsys.readouterr().out
        assert "JQL Query: assignee = currentUser() AND statusCategory != Done" in out

    def test_current_status(self, monkeypatch, capsys):
        _stub_scans(monkeypatch, gh_tickets={"PROJ-55"})
        gather_core.run_current_status()
        out = capsys.readouterr().out
        assert "--- ACTIVE GIT WORKSPACE ---" in out
        assert "--- OPEN PRs & REVIEWS ---" in out
        assert "Ticket Keys: PROJ-55" in out

    def test_done_for_now(self, monkeypatch, capsys):
        _stub_scans(monkeypatch, handoffs=[{"dir": "~/x", "mtime": "2026-12-24",
                                            "status": "Active", "branch": "main"}])
        gather_core.run_done_for_now()
        out = capsys.readouterr().out
        assert "--- COMMITS AUTHORED TODAY ---" in out
        assert "--- HANDOFFS UPDATED TODAY ---" in out
        assert "~/x" in out

    def test_weekly_summary_jql_window(self, monkeypatch, capsys):
        _stub_scans(monkeypatch)
        gather_core.run_weekly_summary()
        out = capsys.readouterr().out
        assert "WEEKLY SUMMARY GATHER" in out
        assert "JQL Query: assignee = currentUser() AND updated >= -7d ORDER BY updated DESC" in out


class TestFindTicket:
    def test_matches_branch_log_dirs_and_handoffs(self, tmp_path, monkeypatch, make_git_repo, capsys):
        repo, _ = make_git_repo("PROJ-777-repo", branch="feature/PROJ-777",
                                commits=["fix: PROJ-777 thing"])
        handoff_dir = tmp_path / "someproject"
        handoff_dir.mkdir()
        (handoff_dir / "HANDOFF.md").write_text("Context for PROJ-777 here.\n")
        monkeypatch.setattr(gather_core, "CODE_DIR", str(tmp_path))

        def no_gh(*a, **kw):
            raise FileNotFoundError("gh not installed")
        monkeypatch.setattr("gather_core.subprocess.check_output", no_gh)

        gather_core.run_find_ticket("proj-777")
        out = capsys.readouterr().out
        assert "PROJ-777-repo" in out
        assert "(HANDOFF.md)" in out


class TestCliDispatch:
    def test_unknown_mode_exits_nonzero(self):
        result = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS_DIR, "gather_core.py"), "no-such-mode"],
            capture_output=True, text=True,
        )
        assert result.returncode == 1
        assert "Unknown mode: no-such-mode" in result.stdout

    def test_find_ticket_mode_passes_ticket_arg(self, monkeypatch):
        seen = {}
        monkeypatch.setattr(gather_core, "run_find_ticket",
                            lambda t: seen.setdefault("ticket", t))
        gather_core.main(["find-ticket", "proj-777"])
        assert seen["ticket"] == "proj-777"

    def test_find_ticket_mode_without_arg(self, monkeypatch):
        seen = {}
        monkeypatch.setattr(gather_core, "run_find_ticket",
                            lambda t: seen.setdefault("ticket", t))
        gather_core.main(["find-ticket"])
        assert seen["ticket"] == ""

    def test_known_modes_dispatch(self, monkeypatch):
        called = []
        for fn in ("run_start_my_day", "run_current_status",
                   "run_done_for_now", "run_weekly_summary"):
            monkeypatch.setattr(gather_core, fn, lambda f=fn: called.append(f))
        for mode in ("start-my-day", "current-status", "done-for-now",
                     "weekly-summary"):
            assert gather_core.main([mode]) is None
        assert sorted(called) == ["run_current_status", "run_done_for_now",
                                  "run_start_my_day", "run_weekly_summary"]
