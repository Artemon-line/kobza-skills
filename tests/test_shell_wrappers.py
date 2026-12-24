"""Tests for the bash wrapper scripts in skills/start-my-day/scripts/.

Each wrapper must exec `python3 $SCRIPT_DIR/gather_core.py <mode>` with a
stable argv. We intercept python3 with a PATH stub that records argv, so
the real gatherer (and any network access) never runs.
"""

import os
import subprocess

import pytest

SCRIPTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..",
                                           "skills", "start-my-day", "scripts"))
GATHER_CORE = os.path.join(SCRIPTS_DIR, "gather_core.py")

MODE_WRAPPERS = [
    ("start-my-day-gather.sh", "start-my-day"),
    ("current-status-gather.sh", "current-status"),
    ("done-for-now-sync.sh", "done-for-now"),
    ("weekly-summary-gather.sh", "weekly-summary"),
]


@pytest.fixture
def stubbed_python3(tmp_path):
    """Put a fake `python3` first on PATH; returns the capture file path."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "python3"
    capture = tmp_path / "argv.txt"
    stub.write_text(
        '#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "$CAPTURE_FILE"\n'
    )
    stub.chmod(0o755)
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    env["CAPTURE_FILE"] = str(capture)
    return env, capture


def _run_wrapper(name, env, *args):
    return subprocess.run(
        ["bash", os.path.join(SCRIPTS_DIR, name), *args],
        env=env, capture_output=True, text=True,
    )


@pytest.mark.parametrize("wrapper,mode", MODE_WRAPPERS)
def test_wrapper_execs_gather_core_with_mode(stubbed_python3, wrapper, mode):
    env, capture = stubbed_python3
    result = _run_wrapper(wrapper, env)
    assert result.returncode == 0, result.stderr
    assert capture.read_text().splitlines() == [GATHER_CORE, mode]


def test_find_ticket_wrapper_passes_ticket(stubbed_python3):
    env, capture = stubbed_python3
    result = _run_wrapper("find-ticket-workdir.sh", env, "PROJ-777")
    assert result.returncode == 0, result.stderr
    assert capture.read_text().splitlines() == [GATHER_CORE, "find-ticket", "PROJ-777"]


def test_find_ticket_wrapper_requires_argument(stubbed_python3):
    env, capture = stubbed_python3
    result = _run_wrapper("find-ticket-workdir.sh", env)
    assert result.returncode == 1
    assert "Usage" in result.stdout + result.stderr
    assert not capture.exists()  # python3 must never have been invoked


@pytest.mark.parametrize("wrapper,mode", MODE_WRAPPERS)
def test_wrappers_pass_shellcheck(wrapper, mode):
    shellcheck = subprocess.run(["shellcheck", os.path.join(SCRIPTS_DIR, wrapper)],
                                capture_output=True, text=True)
    if shellcheck.returncode != 0:
        pytest.fail(f"shellcheck on {wrapper}:\n{shellcheck.stdout}")
