"""GitHub Actions entry point for collecting CI failure context and proposing a fix."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from ci_fixer import __version__
from ci_fixer.core import (
    DEFAULT_SERVER_URL,
    Failure,
    Settings,
    bound_failed_steps,
    build_comment,
    build_prompt,
    extract_key_lines,
    is_trusted_url,
    mask_secrets,
    pull_request_skip_reason,
    skip_reason,
    trusted_marker_bodies,
)

TASKS_PATH = "/agents/repos/{repo}/tasks"
API_VERSION = "2026-03-10"
DEFAULT_API_URL = "https://api.github.com"
GH_TIMEOUT_SECONDS = 60
API_TIMEOUT_SECONDS = 30
# Upper bound on failed-log bytes read into memory; key lines come from the start of the log.
MAX_LOG_BYTES = 5 * 1024 * 1024
TASK_ATTEMPTS = 3
MAX_RETRY_AFTER_SECONDS = 30
# Task creation is not idempotent, so retry only responses that mean "not processed". Timeouts
# and other 5xx responses are not retried because the task may already exist.
RETRYABLE_STATUS = frozenset({429, 503})


@dataclass(frozen=True)
class Outcome:
    """Machine-readable result, logged as one JSON line for audit and monitoring."""

    status: str  # skipped | dry_run | task_started | prompt_posted
    detail: str
    pr_number: int | None = None
    head_sha: str | None = None
    run_id: int | None = None
    task_id: str | None = None


def gh(*args: str, stdin: str | None = None) -> str:
    """Run GitHub CLI with a timeout and surface failures without leaking token shapes."""
    try:
        # gh is resolved from PATH on the GitHub-hosted runner; arguments never pass via a shell.
        result = subprocess.run(  # noqa: S603
            ["gh", *args],  # noqa: S607
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
            timeout=GH_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"gh {args[0]} timed out after {GH_TIMEOUT_SECONDS}s") from error
    if result.returncode:
        stderr = mask_secrets(result.stderr.strip())[:500]
        raise RuntimeError(f"gh {' '.join(args[:2])} failed: {stderr}")
    return result.stdout


def read_failed_log(repo: str, run_id: int, max_bytes: int = MAX_LOG_BYTES) -> str:
    """Stream failed-step logs, stopping at ``max_bytes`` so a huge log cannot exhaust memory."""
    command = ["gh", "run", "view", str(run_id), "--repo", repo, "--log-failed"]
    with (
        tempfile.TemporaryFile() as stderr_file,
        subprocess.Popen(  # noqa: S603 - fixed argument list, no shell
            command, stdout=subprocess.PIPE, stderr=stderr_file
        ) as process,
    ):
        watchdog = threading.Timer(GH_TIMEOUT_SECONDS, process.kill)
        watchdog.start()
        try:
            assert process.stdout is not None  # noqa: S101 - guaranteed by stdout=PIPE
            data = process.stdout.read(max_bytes + 1)
            truncated = len(data) > max_bytes
            if truncated:
                process.kill()
            process.wait()
        finally:
            watchdog.cancel()
        if process.returncode and not truncated:
            stderr_file.seek(0)
            stderr = mask_secrets(stderr_file.read(2000).decode("utf-8", "replace").strip())
            raise RuntimeError(f"gh run view failed: {stderr[:500]}")
    if truncated:
        print(f"Failed log exceeded {max_bytes} bytes; only the first part was scanned.")
    return data[:max_bytes].decode("utf-8", errors="replace")


def load_event(event_path: str) -> dict[str, Any]:
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Unable to read workflow event: {error}") from error
    if not isinstance(event, dict):
        raise RuntimeError("Workflow event must be a JSON object")
    return event


def failed_steps(repo: str, run_id: int) -> list[str]:
    pages = json.loads(
        gh("api", "--paginate", "--slurp", f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100")
    )
    return [
        f"{job['name']} / {step['name']}"
        for page in pages
        for job in page.get("jobs", [])
        if job.get("conclusion") == "failure"
        for step in job.get("steps", [])
        if step.get("conclusion") == "failure"
    ]


def get_pull_request(repo: str, pr_number: int) -> dict[str, Any]:
    pr = json.loads(gh("api", f"repos/{repo}/pulls/{pr_number}"))
    if not isinstance(pr, dict):
        raise RuntimeError("Pull request API returned an unexpected response")
    return pr


def list_comments(repo: str, pr_number: int) -> list[dict[str, Any]]:
    pages = json.loads(
        gh(
            "api",
            "--paginate",
            "--slurp",
            f"repos/{repo}/issues/{pr_number}/comments?per_page=100",
        )
    )
    return [comment for page in pages for comment in page if isinstance(comment, dict)]


def _retry_delay(error: urllib.error.HTTPError, attempt: int) -> float:
    retry_after = error.headers.get("Retry-After") if error.headers else None
    if retry_after and retry_after.isdigit():
        return min(float(retry_after), MAX_RETRY_AFTER_SECONDS)
    return float(min(2**attempt, MAX_RETRY_AFTER_SECONDS))


def start_copilot_task(
    repo: str,
    token: str,
    prompt: str,
    base_ref: str,
    *,
    api_url: str = DEFAULT_API_URL,
    attempts: int = TASK_ATTEMPTS,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    url = api_url.rstrip("/") + TASKS_PATH.format(repo=repo)
    if not url.startswith("https://"):
        raise RuntimeError("Refusing to send the agent credential to a non-HTTPS API URL")
    body = json.dumps({"prompt": prompt, "base_ref": base_ref, "create_pull_request": True})
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(  # noqa: S310 - HTTPS enforced above
            url,
            data=body.encode(),
            method="POST",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": API_VERSION,
                "User-Agent": f"ci-fixer/{__version__}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=API_TIMEOUT_SECONDS) as response:  # noqa: S310
                task = json.load(response)
        except urllib.error.HTTPError as error:
            request_id = (
                error.headers.get("X-GitHub-Request-Id", "unknown") if error.headers else ""
            )
            if error.code not in RETRYABLE_STATUS or attempt == attempts:
                raise RuntimeError(
                    f"Copilot tasks API returned HTTP {error.code} (request id {request_id})"
                ) from error
            delay = _retry_delay(error, attempt)
        except urllib.error.URLError as error:
            # Connection-level failures happen before the request is processed, so a retry
            # cannot create a duplicate task. Read timeouts surface as TimeoutError instead.
            if attempt == attempts:
                raise RuntimeError(f"Copilot tasks API unreachable: {error.reason}") from error
            delay = float(2**attempt)
        else:
            if not isinstance(task, dict):
                raise RuntimeError("Copilot tasks API returned an unexpected response")
            return task
        print(f"Copilot tasks API attempt {attempt} failed; retrying in {delay:.0f}s")
        sleep(delay)
    raise RuntimeError("Copilot tasks API retries exhausted")  # pragma: no cover


def _select_pull_request(event: Mapping[str, Any], run: Mapping[str, Any]) -> dict[str, Any] | None:
    """Pick the linked pull request whose base is this repository, not just the first one."""
    repository_id = (event.get("repository") or {}).get("id")
    for pr in run.get("pull_requests") or []:
        if (
            isinstance(pr, dict)
            and ((pr.get("base") or {}).get("repo") or {}).get("id") == repository_id
        ):
            return pr
    return None


def _write_summary(env: Mapping[str, str], text: str) -> None:
    summary = env.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as summary_file:
            summary_file.write(text + "\n")


def run(env: Mapping[str, str]) -> Outcome:
    """Evaluate one ``workflow_run`` event and propose a fix when policy allows it."""
    repo = env.get("GITHUB_REPOSITORY")
    event_path = env.get("GITHUB_EVENT_PATH")
    if not repo or not event_path:
        raise RuntimeError("GITHUB_REPOSITORY and GITHUB_EVENT_PATH are required")
    settings = Settings.from_env(env)
    server_url = env.get("GITHUB_SERVER_URL") or DEFAULT_SERVER_URL
    api_url = env.get("GITHUB_API_URL") or DEFAULT_API_URL

    event = load_event(event_path)
    run_data = event.get("workflow_run")
    if not isinstance(run_data, dict):
        raise RuntimeError("Workflow event is missing workflow_run data")
    run_id = int(run_data["id"])
    head_sha = str(run_data["head_sha"])
    head_branch = str(run_data["head_branch"])

    linked = _select_pull_request(event, run_data)
    if linked is None:
        return Outcome("skipped", "no pull request in this repository is linked to the run")
    pr_number = int(linked["number"])
    default_branch = (event.get("repository") or {}).get("default_branch")
    if not isinstance(default_branch, str):
        raise RuntimeError("Workflow event is missing the repository default branch")

    def skipped(reason: str) -> Outcome:
        return Outcome("skipped", reason, pr_number, head_sha, run_id)

    pr = get_pull_request(repo, pr_number)
    reason = pull_request_skip_reason(pr, repo=repo, run_head_sha=head_sha, settings=settings)
    if reason:
        return skipped(reason)

    trusted = trusted_marker_bodies(list_comments(repo, pr_number), settings.bot_login)
    reason = skip_reason(
        head_branch,
        str(pr["base"]["ref"]),
        default_branch,
        trusted,
        head_sha,
        max_proposals=settings.max_proposals_per_pr,
    )
    if reason:
        return skipped(reason)

    try:
        log_text = read_failed_log(repo, run_id)
    except RuntimeError as error:
        print(f"Could not read failed logs; proceeding with failure metadata only: {error}")
        log_text = ""

    failure = Failure(
        repo=repo,
        pr_number=pr_number,
        head_branch=head_branch,
        head_sha=head_sha,
        run_url=str(run_data["html_url"]),
        failed_steps=bound_failed_steps(failed_steps(repo, run_id)),
        key_lines=tuple(extract_key_lines(log_text)),
    )
    prompt = build_prompt(failure)

    if settings.dry_run:
        _write_summary(env, "**Dry run:** no task started and no comment posted.\n")
        _write_summary(env, build_comment(failure, prompt))
        return Outcome(
            "dry_run", "proposal rendered to the step summary", pr_number, head_sha, run_id
        )

    task_url = None
    task_id = None
    token = env.get("COPILOT_AGENT_TOKEN", "")
    if token:
        try:
            task = start_copilot_task(repo, token, prompt, failure.head_branch, api_url=api_url)
            task_id = str(task.get("id")) if task.get("id") is not None else None
            candidate = task.get("html_url") or task.get("url")
            if is_trusted_url(candidate, server_url):
                task_url = candidate
            else:
                print("Copilot task URL was missing or not on the GitHub host; omitting the link.")
            print(f"Started Copilot task {task_id} ({task.get('state')})")
        except (OSError, ValueError, RuntimeError) as error:  # URLError/TimeoutError are OSError
            print(f"Could not start Copilot task; posting manual prompt instead: {error}")

    comment = build_comment(failure, prompt, task_url)
    if task_id and not task_url:
        comment += f"\n\nCopilot task `{task_id}` was started; find it in the Copilot task list."
    try:
        gh(
            "pr",
            "comment",
            str(pr_number),
            "--repo",
            repo,
            "--body-file",
            "-",
            stdin=comment,
        )
    except RuntimeError as error:
        if task_id:
            # Without the marker comment, a re-run would not see this proposal: say so loudly.
            raise RuntimeError(
                f"Copilot task {task_id} started but the PR comment failed; "
                f"close duplicate tasks before re-running: {error}"
            ) from error
        raise
    print(f"Commented on PR #{pr_number}")
    _write_summary(env, comment)
    status = "task_started" if task_id else "prompt_posted"
    return Outcome(status, f"commented on PR #{pr_number}", pr_number, head_sha, run_id, task_id)


def _annotation(level: str, message: str) -> str:
    """Format a workflow command with data escaped so text cannot inject further commands."""
    escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return f"::{level} title=CI fixer::{escaped}"


def main() -> int:
    """Console entry point: always handles errors, even when invoked as ``ci-fixer``."""
    try:
        outcome = run(os.environ)
    except (KeyError, TypeError, ValueError, RuntimeError, OSError) as error:
        detail = mask_secrets(f"{type(error).__name__}: {error}")
        print(_annotation("error", detail), file=sys.stderr)
        print(json.dumps({"event": "ci_fixer_outcome", "status": "error", "version": __version__}))
        return 1
    if outcome.status == "skipped":
        print(f"Skipped: {outcome.detail}")
        _write_summary(os.environ, f"CI fixer skipped: {outcome.detail}")
    print(json.dumps({"event": "ci_fixer_outcome", "version": __version__, **asdict(outcome)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
