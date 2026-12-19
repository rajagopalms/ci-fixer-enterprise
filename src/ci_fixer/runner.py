"""The step-by-step flow of CI Fixer: talk to GitHub, decide, and post the result.

New here? Start with :func:`run`. It's written as numbered steps that match
docs/how-it-works.md:

1. Read what happened (GitHub saves details of the failed run in a file for us).
2. Look up the pull request as it is now, and stay quiet if it's closed, outdated, or opted out.
3. Check CI Fixer's own earlier comments, so it doesn't repeat itself.
4. Collect the evidence: which steps failed, and the useful error lines.
5. Write the request for Copilot.
6. In practice mode, stop here and show the result on the run's summary page.
7. Optionally ask Copilot directly.
8. Post the comment on the pull request.

The decisions (what to keep, when to stay quiet, how to word things) live in ``core.py``. This
file only gathers information and carries out the result. It talks to GitHub in two ways:

- the ``gh`` command-line tool, which is pre-installed on GitHub's runners, for reading the run,
  the pull request, and its comments, and for posting the comment;
- a direct web request for starting a Copilot task.

The tests in ``tests/test_runner.py`` replace both with fakes, so they never contact GitHub.
"""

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

# --- Fixed values ---------------------------------------------------------------------------

# Where to send "please start a Copilot task" requests, and which version of GitHub's API to use.
TASKS_PATH = "/agents/repos/{repo}/tasks"
API_VERSION = "2026-03-10"
DEFAULT_API_URL = "https://api.github.com"  # GitHub Enterprise sets GITHUB_API_URL instead

GH_TIMEOUT_SECONDS = 60  # longest wait for any one gh command
API_TIMEOUT_SECONDS = 30  # longest wait for the Copilot service to answer
# Most failure logs are small, but a broken test can print gigabytes. Only the first 5 MB is
# read; the useful error lines are almost always near the start.
MAX_LOG_BYTES = 5 * 1024 * 1024

# Retrying the Copilot request: up to 3 tries, waiting at most 30 seconds between them.
TASK_ATTEMPTS = 3
MAX_RETRY_AFTER_SECONDS = 30
# Sending the same "start a task" request twice could start two tasks. So we only retry when
# GitHub's answer clearly means "I didn't do anything": 429 (too many requests, slow down) and
# 503 (temporarily unavailable). Other errors, or no answer at all, are not retried, because the
# task may already have been created.
RETRYABLE_STATUS = frozenset({429, 503})


@dataclass(frozen=True)
class Outcome:
    """What happened in this run, printed at the end as one line of JSON.

    Log tools can read that line automatically to count runs and reasons. See the "result line"
    section of docs/settings.md for an example.
    """

    status: str  # skipped | dry_run | task_started | prompt_posted
    detail: str  # a human-readable reason or summary
    pr_number: int | None = None
    head_sha: str | None = None
    run_id: int | None = None
    task_id: str | None = None


# --- Talking to GitHub -----------------------------------------------------------------------


def gh(*args: str, stdin: str | None = None) -> str:
    """Run one ``gh`` command and return what it printed.

    Example: ``gh("api", "repos/owner/name/pulls/12")`` returns the pull request as JSON text.
    If the command fails or takes longer than ``GH_TIMEOUT_SECONDS``, a ``RuntimeError`` is
    raised, with any secret-looking text in the error message hidden.
    """
    try:
        # The arguments are passed as a list, never through a shell, so text inside them can't
        # be run as extra commands. (The "noqa" notes tell the security linter we checked this.)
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
    """Read the log of the failed steps, but never more than ``max_bytes``.

    Instead of loading the whole log at once, we read it as it arrives and stop at the limit.
    A safety timer stops ``gh`` if it hangs. If ``gh`` reports an error, it is raised as a
    ``RuntimeError`` with secrets hidden.
    """
    command = ["gh", "run", "view", str(run_id), "--repo", repo, "--log-failed"]
    with (
        tempfile.TemporaryFile() as stderr_file,
        subprocess.Popen(  # noqa: S603 - fixed argument list, no shell
            command, stdout=subprocess.PIPE, stderr=stderr_file
        ) as process,
    ):
        # Safety timer: stop gh if it's still running after GH_TIMEOUT_SECONDS.
        watchdog = threading.Timer(GH_TIMEOUT_SECONDS, process.kill)
        watchdog.start()
        try:
            assert process.stdout is not None  # noqa: S101 - guaranteed by stdout=PIPE
            # Read one byte more than the limit, to find out whether there was more to read.
            data = process.stdout.read(max_bytes + 1)
            truncated = len(data) > max_bytes
            if truncated:
                process.kill()
            process.wait()
        finally:
            watchdog.cancel()
        # If we stopped gh ourselves because the log was too long, that isn't an error.
        if process.returncode and not truncated:
            stderr_file.seek(0)
            stderr = mask_secrets(stderr_file.read(2000).decode("utf-8", "replace").strip())
            raise RuntimeError(f"gh run view failed: {stderr[:500]}")
    if truncated:
        print(f"Failed log exceeded {max_bytes} bytes; only the first part was scanned.")
    return data[:max_bytes].decode("utf-8", errors="replace")


def load_event(event_path: str) -> dict[str, Any]:
    """Read the file where GitHub describes the event that started this workflow.

    For CI Fixer, that's the finished CI run: its ID, commit, branch, and linked pull requests.
    """
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Unable to read workflow event: {error}") from error
    if not isinstance(event, dict):
        raise RuntimeError("Workflow event must be a JSON object")
    return event


def failed_steps(repo: str, run_id: int) -> list[str]:
    """List the failed steps of a run as ``"job / step"``, e.g. ``"checks / Tests"``.

    ``--paginate --slurp`` asks gh to fetch every page of results and return them together.
    """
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
    """Fetch the pull request as it is right now (state, latest commit, labels, ...)."""
    pr = json.loads(gh("api", f"repos/{repo}/pulls/{pr_number}"))
    if not isinstance(pr, dict):
        raise RuntimeError("Pull request API returned an unexpected response")
    return pr


def list_comments(repo: str, pr_number: int) -> list[dict[str, Any]]:
    """Fetch every comment on the pull request, including who wrote each one."""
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
    """How long to wait before trying again.

    If GitHub says how long to wait (the ``Retry-After`` header), use that. Otherwise wait
    2, 4, 8... seconds, doubling each time. Either way, never more than 30 seconds.
    """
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
    """Ask GitHub to start a Copilot coding task, and return GitHub's description of it.

    Copilot will work on ``base_ref`` (the pull request's branch) and open a pull request with
    its suggestion. The credential is only ever sent over a secure (https) connection.
    ``sleep`` can be replaced in tests so they don't actually wait.
    """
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
            # We couldn't even connect, so GitHub never received the request and retrying can't
            # start a second task. (Waiting too long for an answer is a different error,
            # TimeoutError, which is deliberately not retried.)
            if attempt == attempts:
                raise RuntimeError(f"Copilot tasks API unreachable: {error.reason}") from error
            delay = float(2**attempt)
        else:
            if not isinstance(task, dict):
                raise RuntimeError("Copilot tasks API returned an unexpected response")
            return task
        # Only reached for errors that are safe to retry.
        print(f"Copilot tasks API attempt {attempt} failed; retrying in {delay:.0f}s")
        sleep(delay)
    raise RuntimeError("Copilot tasks API retries exhausted")  # pragma: no cover


def _select_pull_request(event: Mapping[str, Any], run: Mapping[str, Any]) -> dict[str, Any] | None:
    """Find the pull request in *this* repository among those linked to the run.

    A run can be linked to pull requests in other repositories too, so we match on the
    repository's ID rather than just taking the first one.
    """
    repository_id = (event.get("repository") or {}).get("id")
    for pr in run.get("pull_requests") or []:
        if (
            isinstance(pr, dict)
            and ((pr.get("base") or {}).get("repo") or {}).get("id") == repository_id
        ):
            return pr
    return None


def _write_summary(env: Mapping[str, str], text: str) -> None:
    """Add text to the run's summary page (GitHub gives us the file path to write to)."""
    summary = env.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as summary_file:
            summary_file.write(text + "\n")


def run(env: Mapping[str, str]) -> Outcome:
    """Handle one failed CI run from start to finish, and report what happened.

    ``env`` holds the environment variables that GitHub and the workflow provide. Each step
    below either moves on, or stops and returns an :class:`Outcome` explaining why.
    """
    # Step 1: read what happened -------------------------------------------------------------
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

    # Step 2: look up the pull request as it is now -----------------------------------------
    linked = _select_pull_request(event, run_data)
    if linked is None:
        return Outcome("skipped", "no pull request in this repository is linked to the run")
    pr_number = int(linked["number"])
    default_branch = (event.get("repository") or {}).get("default_branch")
    if not isinstance(default_branch, str):
        raise RuntimeError("Workflow event is missing the repository default branch")

    # A small shortcut for "stay quiet, and record why".
    def skipped(reason: str) -> Outcome:
        return Outcome("skipped", reason, pr_number, head_sha, run_id)

    pr = get_pull_request(repo, pr_number)
    reason = pull_request_skip_reason(pr, repo=repo, run_head_sha=head_sha, settings=settings)
    if reason:
        return skipped(reason)

    # Step 3: check CI Fixer's own earlier comments (ignoring look-alikes from other people) ----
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

    # Step 4: collect the evidence ------------------------------------------------------------
    # If the log can't be read, carry on with just the failed step names; that's still useful.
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
    # Step 5: write the request for Copilot -------------------------------------------------
    prompt = build_prompt(failure)

    # Step 6: in practice mode, show the result on the summary page and stop ----------------
    if settings.dry_run:
        _write_summary(
            env,
            "**Dry run (practice mode):** nothing was posted and Copilot was not contacted. "
            "This is the comment CI Fixer would have posted:\n",
        )
        _write_summary(env, build_comment(failure, prompt))
        return Outcome(
            "dry_run", "proposal rendered to the step summary", pr_number, head_sha, run_id
        )

    # Step 7: optionally ask Copilot directly -----------------------------------------------
    # Only if the COPILOT_AGENT_TOKEN secret is set. If anything goes wrong, fall back to
    # posting the request for a person to copy.
    task_url = None
    task_id = None
    token = env.get("COPILOT_AGENT_TOKEN", "")
    if token:
        try:
            task = start_copilot_task(repo, token, prompt, failure.head_branch, api_url=api_url)
            task_id = str(task.get("id")) if task.get("id") is not None else None
            candidate = task.get("html_url") or task.get("url")
            # Only link to the task if the address is a secure link on GitHub itself.
            if is_trusted_url(candidate, server_url):
                task_url = candidate
            else:
                print("Copilot task URL was missing or not on the GitHub host; omitting the link.")
            print(f"Started Copilot task {task_id} ({task.get('state')})")
        except (OSError, ValueError, RuntimeError) as error:  # URLError/TimeoutError are OSError
            print(f"Could not start Copilot task; posting manual prompt instead: {error}")

    # Step 8: post the comment on the pull request ------------------------------------------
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
            # CI Fixer looks for its own comment to avoid repeating itself. Without it, a re-run
            # would ask Copilot again, so fail loudly and give the task ID for cleaning up.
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
    """Format a message that GitHub shows as a red error (or yellow warning) on the run.

    GitHub treats lines starting with ``::`` as instructions. Encoding ``%`` and line breaks
    stops text inside the message from sneaking in instructions of its own.
    """
    escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return f"::{level} title=CI fixer::{escaped}"


def main() -> int:
    """Start CI Fixer, print the result line, and return 0 for success or 1 for an error.

    This is what both ``python -m ci_fixer`` (used by the workflow) and the ``ci-fixer``
    command run. Expected errors are shown as a clear message instead of a long Python
    traceback, with any secret-looking text hidden.
    """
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
