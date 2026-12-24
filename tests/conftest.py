"""Shared fixtures for the kobza-skills test suite.

Puts skills/start-my-day/scripts on sys.path so `import gather_core` works,
and provides tmp-dir helpers for git fixtures. All external CLIs (gh, glab)
are mocked in tests; git itself is used for real against throwaway repos.
"""

import os
import subprocess
import sys

import pytest

SCRIPTS_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "skills", "start-my-day", "scripts",
)
SCRIPTS_DIR = os.path.abspath(SCRIPTS_DIR)

sys.path.insert(0, SCRIPTS_DIR)


@pytest.fixture
def make_git_repo(tmp_path):
    """Factory: create a real git repo with local identity and optional commit.

    Returns (repo_path, run) where run(cmd) executes git in the repo.
    """
    def _make(name: str, branch: str = None, commits=None,
              user_name: str = "Test User", user_email: str = "test@example.com"):
        repo = tmp_path / name
        repo.mkdir(parents=True)
        run = lambda *cmd: subprocess.run(
            ["git", "-C", str(repo), *cmd],
            check=True, capture_output=True, text=True,
        )
        run("init", "-q")
        run("config", "user.name", user_name)
        run("config", "user.email", user_email)
        if branch and branch != "master":
            run("checkout", "-q", "-b", branch)
        for message in (commits or []):
            (repo / "README.md").write_text(message + "\n")
            run("add", "-A")
            run("commit", "-q", "-m", message)
        return repo, run
    return _make


@pytest.fixture
def fake_check_output(monkeypatch):
    """Replace gather_core.subprocess.check_output with a route table.

    Usage: fake_check_output({("gh", "search", "prs"): '{"..." }', ...}) —
    keys are argv prefixes. Unmatched calls raise AssertionError so tests
    notice unexpected subprocess traffic.
    """
    def _install(routes, default=None):
        def fake(cmd, *args, **kwargs):
            for prefix, result in routes.items():
                if tuple(cmd[:len(prefix)]) == tuple(prefix):
                    return result
            if default is not None:
                return default
            raise AssertionError(f"unexpected subprocess call: {cmd}")
        monkeypatch.setattr("gather_core.subprocess.check_output", fake)
        return fake
    return _install
