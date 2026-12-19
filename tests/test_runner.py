"""Tests for the step-by-step flow in src/ci_fixer/runner.py.

These tests never contact GitHub. Instead they swap the real GitHub calls for fakes:

- ``FakeGitHub`` stands in for the ``gh`` command and records every comment "posted";
- ``scripted_urlopen`` stands in for the Copilot web request and plays back chosen answers;
- ``fake_popen`` replaces ``gh`` with a tiny Python program, to test reading long logs for real.

pytest's ``monkeypatch`` fixture does the swapping and undoes it after each test. Run the tests
with:  python -m pytest -v
"""

import io
import json
import subprocess
import sys
import urllib.error
from email.message import Message

import pytest

from ci_fixer import runner
from ci_fixer.core import MARKER

REPO = "example/project"
SHA = "abcdef0123456789"
BOT = {"login": "github-actions[bot]"}


def make_event(**run_overrides):
    """Build a sample of the file GitHub writes to describe a finished CI run."""
    run = {
        "id": 99,
        "head_sha": SHA,
        "head_branch": "feature/discount",
        "html_url": f"https://github.com/{REPO}/actions/runs/99",
        "pull_requests": [{"number": 12, "base": {"ref": "main", "repo": {"id": 1}}}],
    }
    run.update(run_overrides)
    return {"workflow_run": run, "repository": {"id": 1, "default_branch": "main"}}


def make_pr(**overrides):
    """Build a sample pull request, shaped like GitHub's API response."""
    pr = {
        "number": 12,
        "state": "open",
        "draft": False,
        "labels": [],
        "head": {"sha": SHA, "repo": {"full_name": REPO}},
        "base": {"ref": "main", "repo": {"full_name": REPO}},
    }
    pr.update(overrides)
    return pr


class FakeGitHub:
    """Pretends to be the ``gh`` command.

    It answers with sample data for the pull request, its comments, and the failed jobs, and
    keeps every posted comment in ``self.posted`` so tests can check what would have appeared.
    """

    def __init__(self, pr=None, comments=(), jobs=None, fail_comment=False):
        self.pr = pr or make_pr()
        self.comments = list(comments)
        self.jobs = jobs or [
            {
                "name": "checks",
                "conclusion": "failure",
                "steps": [
                    {"name": "Lint", "conclusion": "success"},
                    {"name": "Tests", "conclusion": "failure"},
                ],
            }
        ]
        self.fail_comment = fail_comment
        self.posted = []

    def __call__(self, *args, stdin=None):
        if args[:2] == ("pr", "comment"):
            if self.fail_comment:
                raise RuntimeError("gh pr comment failed: HTTP 502")
            self.posted.append(stdin)
            return ""
        path = args[-1]
        if path.endswith(f"/pulls/{self.pr['number']}"):
            return json.dumps(self.pr)
        if "/comments" in path:
            return json.dumps([self.comments])
        if "/jobs" in path:
            return json.dumps([{"jobs": self.jobs}])
        raise AssertionError(f"unexpected gh call: {args}")


@pytest.fixture
def env(tmp_path):
    """The environment variables GitHub would provide, pointing at a sample event file."""
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(make_event()), encoding="utf-8")
    return {
        "GITHUB_REPOSITORY": REPO,
        "GITHUB_EVENT_PATH": str(event_path),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md"),
    }


@pytest.fixture
def fake_gh(monkeypatch):
    """Replace the real gh command and log reader with fakes for the length of one test."""
    fake = FakeGitHub()
    monkeypatch.setattr(runner, "gh", fake)
    monkeypatch.setattr(
        runner,
        "read_failed_log",
        lambda repo, run_id: "checks\tTests\t2026-12-19T10:00:00Z FAILED tests/test_x.py::t\n",
    )
    return fake


def write_event(env, event):
    with open(env["GITHUB_EVENT_PATH"], "w", encoding="utf-8") as handle:
        json.dump(event, handle)


def test_manual_prompt_is_posted_without_agent_token(env, fake_gh):
    outcome = runner.run(env)

    assert outcome.status == "prompt_posted"
    assert outcome.pr_number == 12
    assert len(fake_gh.posted) == 1
    comment = fake_gh.posted[0]
    assert comment.startswith(f"{MARKER} sha={SHA} -->")
    assert "`checks / Tests`" in comment
    assert "FAILED tests/test_x.py::t" in comment
    with open(env["GITHUB_STEP_SUMMARY"], encoding="utf-8") as summary:
        assert MARKER in summary.read()


def test_task_is_started_and_linked_when_token_is_configured(env, fake_gh, monkeypatch):
    calls = []

    def fake_task(repo, token, prompt, base_ref, *, api_url):
        calls.append((repo, token, base_ref, api_url))
        return {"id": 7, "state": "queued", "html_url": "https://github.com/copilot/tasks/7"}

    monkeypatch.setattr(runner, "start_copilot_task", fake_task)
    env |= {"COPILOT_AGENT_TOKEN": "t", "GITHUB_API_URL": "https://api.example.ghe.com"}

    outcome = runner.run(env)

    assert outcome.status == "task_started"
    assert outcome.task_id == "7"
    assert calls == [(REPO, "t", "feature/discount", "https://api.example.ghe.com")]
    assert "https://github.com/copilot/tasks/7" in fake_gh.posted[0]


def test_untrusted_task_url_is_not_linked(env, fake_gh, monkeypatch):
    monkeypatch.setattr(
        runner,
        "start_copilot_task",
        lambda *args, **kwargs: {"id": 8, "html_url": "https://evil.example/x"},
    )
    env["COPILOT_AGENT_TOKEN"] = "t"

    outcome = runner.run(env)

    assert outcome.status == "task_started"
    assert "evil.example" not in fake_gh.posted[0]
    assert "Copilot task `8` was started" in fake_gh.posted[0]


def test_task_api_failure_falls_back_to_manual_prompt(env, fake_gh, monkeypatch):
    def broken(*args, **kwargs):
        raise urllib.error.URLError("unreachable")

    monkeypatch.setattr(runner, "start_copilot_task", broken)
    env["COPILOT_AGENT_TOKEN"] = "t"

    outcome = runner.run(env)

    assert outcome.status == "prompt_posted"
    assert "No automatic task was started" in fake_gh.posted[0]


def test_comment_failure_after_task_start_is_reported_loudly(env, monkeypatch):
    monkeypatch.setattr(runner, "gh", FakeGitHub(fail_comment=True))
    monkeypatch.setattr(runner, "read_failed_log", lambda repo, run_id: "")
    monkeypatch.setattr(runner, "start_copilot_task", lambda *a, **k: {"id": 9})
    env["COPILOT_AGENT_TOKEN"] = "t"

    with pytest.raises(RuntimeError, match="task 9 started but the PR comment failed"):
        runner.run(env)


def test_comment_failure_without_task_propagates(env, monkeypatch):
    monkeypatch.setattr(runner, "gh", FakeGitHub(fail_comment=True))
    monkeypatch.setattr(runner, "read_failed_log", lambda repo, run_id: "")

    with pytest.raises(RuntimeError, match="HTTP 502"):
        runner.run(env)


def test_dry_run_posts_nothing_and_starts_no_task(env, fake_gh, monkeypatch):
    def must_not_run(*args, **kwargs):
        raise AssertionError("dry run must not start a task")

    monkeypatch.setattr(runner, "start_copilot_task", must_not_run)
    env |= {"CI_FIXER_DRY_RUN": "true", "COPILOT_AGENT_TOKEN": "t"}

    outcome = runner.run(env)

    assert outcome.status == "dry_run"
    assert fake_gh.posted == []
    with open(env["GITHUB_STEP_SUMMARY"], encoding="utf-8") as summary:
        assert "Dry run" in summary.read()


def test_forged_marker_does_not_suppress_proposal(env, fake_gh):
    fake_gh.comments = [{"body": f"{MARKER} sha={SHA} -->", "user": {"login": "mallory"}}]

    assert runner.run(env).status == "prompt_posted"


def test_trusted_marker_for_same_commit_skips(env, fake_gh):
    fake_gh.comments = [{"body": f"{MARKER} sha={SHA} -->", "user": BOT}]

    outcome = runner.run(env)

    assert outcome.status == "skipped"
    assert "already has a fix proposal" in outcome.detail
    assert fake_gh.posted == []


def test_stale_run_is_skipped(env, fake_gh):
    fake_gh.pr = make_pr(head={"sha": "1234567890", "repo": {"full_name": REPO}})

    outcome = runner.run(env)

    assert outcome.status == "skipped"
    assert "stale commit" in outcome.detail


def test_pull_request_from_another_repository_is_ignored(env, fake_gh):
    write_event(
        env,
        make_event(pull_requests=[{"number": 5, "base": {"ref": "main", "repo": {"id": 2}}}]),
    )

    outcome = runner.run(env)

    assert outcome.status == "skipped"
    assert "no pull request" in outcome.detail


def test_unreadable_logs_still_produce_a_proposal(env, fake_gh, monkeypatch):
    def broken(repo, run_id):
        raise RuntimeError("gh run view failed")

    monkeypatch.setattr(runner, "read_failed_log", broken)

    assert runner.run(env).status == "prompt_posted"
    assert "no key lines found" in fake_gh.posted[0]


@pytest.mark.parametrize(
    ("env_value", "event", "message"),
    [
        ({"GITHUB_REPOSITORY": ""}, None, "GITHUB_REPOSITORY"),
        ({}, {"workflow_run": None}, "missing workflow_run"),
        ({}, ["not", "an", "object"], "JSON object"),
        ({}, {**make_event(), "repository": {"id": 1}}, "default branch"),
    ],
)
def test_invalid_inputs_raise_clear_errors(env, fake_gh, env_value, event, message):
    env |= env_value
    if event is not None:
        write_event(env, event)

    with pytest.raises(RuntimeError, match=message):
        runner.run(env)


def test_unreadable_event_file(env):
    env["GITHUB_EVENT_PATH"] = env["GITHUB_EVENT_PATH"] + ".missing"

    with pytest.raises(RuntimeError, match="Unable to read workflow event"):
        runner.run(env)


def test_main_reports_errors_as_annotations_without_traceback(monkeypatch, capsys):
    monkeypatch.setattr(
        runner, "run", lambda env: (_ for _ in ()).throw(RuntimeError("bad\nghp_" + "a" * 30))
    )

    assert runner.main() == 1

    captured = capsys.readouterr()
    assert captured.err.startswith("::error title=CI fixer::RuntimeError: bad%0A***")
    assert '"status": "error"' in captured.out


def test_main_logs_structured_outcome(monkeypatch, capsys, tmp_path):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setattr(
        runner, "run", lambda env: runner.Outcome("skipped", "PR #1 is closed", 1, SHA, 99)
    )

    assert runner.main() == 0

    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0] == "Skipped: PR #1 is closed"
    record = json.loads(lines[-1])
    assert record["event"] == "ci_fixer_outcome"
    assert record["status"] == "skipped"
    assert record["version"] == runner.__version__
    assert "skipped" in summary.read_text(encoding="utf-8")


# --- Starting a Copilot task (the web request and its retry rules) ---------------------------


class FakeResponse(io.BytesIO):
    """A pretend web response holding some bytes, usable in a ``with`` block."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def http_error(code, headers=None):
    """Build the error Python raises when a web request gets an HTTP error code, e.g. 503."""
    message = Message()
    for key, value in (headers or {}).items():
        message[key] = value
    return urllib.error.HTTPError("https://api.github.com", code, "error", message, None)


def scripted_urlopen(monkeypatch, outcomes):
    """Replace web requests with a script: each request gets the next answer in ``outcomes``.

    An answer is either a dict (returned as JSON) or an exception (raised). The requests sent are
    returned so tests can inspect them.
    """
    requests = []

    def fake_urlopen(request, timeout):
        requests.append(request)
        outcome = outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return FakeResponse(json.dumps(outcome).encode())

    monkeypatch.setattr(runner.urllib.request, "urlopen", fake_urlopen)
    return requests


def test_task_request_is_authenticated_and_versioned(monkeypatch):
    requests = scripted_urlopen(monkeypatch, [{"id": 1}])

    task = runner.start_copilot_task(REPO, "tkn", "prompt", "feature/x")

    assert task == {"id": 1}
    request = requests[0]
    assert request.full_url == f"https://api.github.com/agents/repos/{REPO}/tasks"
    assert request.get_header("Authorization") == "Bearer tkn"
    assert request.get_header("X-github-api-version") == runner.API_VERSION
    assert json.loads(request.data) == {
        "prompt": "prompt",
        "base_ref": "feature/x",
        "create_pull_request": True,
    }


def test_task_api_retries_rate_limits_honoring_retry_after(monkeypatch):
    scripted_urlopen(monkeypatch, [http_error(429, {"Retry-After": "7"}), {"id": 2}])
    delays = []

    task = runner.start_copilot_task(REPO, "t", "p", "b", sleep=delays.append)

    assert task == {"id": 2}
    assert delays == [7.0]


def test_task_api_retries_connection_failures_with_backoff(monkeypatch):
    scripted_urlopen(monkeypatch, [urllib.error.URLError("refused"), http_error(503), {"id": 3}])
    delays = []

    assert runner.start_copilot_task(REPO, "t", "p", "b", sleep=delays.append) == {"id": 3}
    assert delays == [2.0, 4.0]


def test_task_api_does_not_retry_non_idempotent_failures(monkeypatch):
    requests = scripted_urlopen(monkeypatch, [http_error(500, {"X-GitHub-Request-Id": "ABC:123"})])

    with pytest.raises(RuntimeError, match=r"HTTP 500 \(request id ABC:123\)"):
        runner.start_copilot_task(REPO, "t", "p", "b", sleep=lambda _: None)
    assert len(requests) == 1


def test_task_api_gives_up_after_bounded_attempts(monkeypatch):
    scripted_urlopen(monkeypatch, [urllib.error.URLError("down")] * 3)

    with pytest.raises(RuntimeError, match="unreachable"):
        runner.start_copilot_task(REPO, "t", "p", "b", sleep=lambda _: None)


def test_task_api_rejects_unexpected_payload(monkeypatch):
    scripted_urlopen(monkeypatch, [["not", "a", "dict"]])

    with pytest.raises(RuntimeError, match="unexpected response"):
        runner.start_copilot_task(REPO, "t", "p", "b")


def test_task_api_refuses_non_https_endpoint():
    with pytest.raises(RuntimeError, match="non-HTTPS"):
        runner.start_copilot_task(REPO, "t", "p", "b", api_url="http://api.example")


# --- Running gh commands and reading logs -----------------------------------------------------

PYTHON = sys.executable


def test_gh_masks_secrets_in_error_output(monkeypatch):
    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(command, 1, "", "bad credentials ghp_" + "b" * 30)

    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    with pytest.raises(RuntimeError, match=r"bad credentials \*\*\*"):
        runner.gh("api", "user")


def test_gh_times_out(monkeypatch):
    def fake_run(command, **kwargs):
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    with pytest.raises(RuntimeError, match="timed out"):
        runner.gh("api", "user")


def test_gh_returns_stdout(monkeypatch):
    monkeypatch.setattr(
        runner.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 0, "{}", ""),
    )

    assert runner.gh("api", "user") == "{}"


def fake_popen(monkeypatch, script):
    """Replace the gh command with a Python one-liner so the streaming logic runs for real."""
    real_popen = subprocess.Popen

    def popen(command, **kwargs):
        return real_popen([PYTHON, "-c", script], **kwargs)

    monkeypatch.setattr(runner.subprocess, "Popen", popen)


def test_failed_log_read_is_bounded(monkeypatch, capsys):
    fake_popen(monkeypatch, "import sys; sys.stdout.write('E line\\n' * 100000)")

    text = runner.read_failed_log(REPO, 1, max_bytes=1000)

    assert len(text) == 1000
    assert "only the first part was scanned" in capsys.readouterr().out


def test_failed_log_read_returns_small_logs(monkeypatch):
    fake_popen(monkeypatch, "print('FAILED test_a')")

    assert runner.read_failed_log(REPO, 1).strip() == "FAILED test_a"


def test_failed_log_read_reports_masked_errors(monkeypatch):
    fake_popen(
        monkeypatch,
        "import sys; sys.stderr.write('denied ghp_' + 'c' * 30); sys.exit(1)",
    )

    with pytest.raises(RuntimeError, match=r"gh run view failed: denied \*\*\*"):
        runner.read_failed_log(REPO, 1)


def test_failed_steps_and_comments_are_paginated(monkeypatch):
    fake = FakeGitHub(comments=[{"body": "hi", "user": BOT}, "junk"])
    monkeypatch.setattr(runner, "gh", fake)

    assert runner.failed_steps(REPO, 99) == ["checks / Tests"]
    assert runner.list_comments(REPO, 12) == [{"body": "hi", "user": BOT}]


def test_get_pull_request_rejects_unexpected_payload(monkeypatch):
    monkeypatch.setattr(runner, "gh", lambda *args: "[]")

    with pytest.raises(RuntimeError, match="unexpected response"):
        runner.get_pull_request(REPO, 12)


def test_module_entry_point_fails_closed_without_workflow_context(tmp_path):
    """Smoke-test ``python -m ci_fixer`` exactly as the workflow runs it."""
    env = {"PATH": "", "SYSTEMROOT": runner.os.environ.get("SYSTEMROOT", "")}
    src = str(runner.Path(runner.__file__).resolve().parents[1])
    result = subprocess.run(  # noqa: S603 - fixed interpreter and arguments
        [PYTHON, "-m", "ci_fixer"],
        env=env | {"PYTHONPATH": src},
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
        timeout=60,
    )

    assert result.returncode == 1
    assert "::error title=CI fixer::" in result.stderr
    assert "GITHUB_REPOSITORY and GITHUB_EVENT_PATH are required" in result.stderr
