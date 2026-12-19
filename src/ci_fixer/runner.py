"""GitHub Actions entry point for collecting CI failure context and proposing a fix."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from ci_fixer.core import (
    Failure,
    build_comment,
    build_prompt,
    extract_key_lines,
    skip_reason,
)

TASKS_API = "https://api.github.com/agents/repos/{repo}/tasks"
API_VERSION = "2026-03-10"


def gh(*args: str, stdin: str | None = None) -> str:
    """Run GitHub CLI and surface failures to the workflow log."""
    result = subprocess.run(
        ["gh", *args],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"gh {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def load_event(event_path: str) -> dict[str, Any]:
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Unable to read workflow event: {error}") from error
    if not isinstance(event, dict):
        raise RuntimeError("Workflow event must be a JSON object")
    return event


def failed_steps(repo: str, run_id: int) -> list[str]:
    jobs = json.loads(gh("api", f"repos/{repo}/actions/runs/{run_id}/jobs"))["jobs"]
    return [
        f"{job['name']} / {step['name']}"
        for job in jobs
        if job.get("conclusion") == "failure"
        for step in job.get("steps", [])
        if step.get("conclusion") == "failure"
    ]


def list_comments(repo: str, pr_number: int) -> list[str]:
    pages = json.loads(
        gh(
            "api",
            "--paginate",
            "--slurp",
            f"repos/{repo}/issues/{pr_number}/comments?per_page=100",
        )
    )
    return [
        comment["body"]
        for page in pages
        for comment in page
        if isinstance(comment.get("body"), str)
    ]


def start_copilot_task(repo: str, token: str, prompt: str, base_ref: str) -> dict[str, Any]:
    body = json.dumps(
        {"prompt": prompt, "base_ref": base_ref, "create_pull_request": True}
    ).encode()
    request = urllib.request.Request(
        TASKS_API.format(repo=repo),
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        task = json.load(response)
    if not isinstance(task, dict):
        raise RuntimeError("Copilot tasks API returned an unexpected response")
    return task


def main() -> int:
    repo = os.environ.get("GITHUB_REPOSITORY")
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not repo or not event_path:
        raise RuntimeError("GITHUB_REPOSITORY and GITHUB_EVENT_PATH are required")

    event = load_event(event_path)
    run = event.get("workflow_run")
    if not isinstance(run, dict):
        raise RuntimeError("Workflow event is missing workflow_run data")
    prs = run.get("pull_requests") or []
    if not prs:
        print("No pull request linked to this run: nothing to do.")
        return 0
    pr = prs[0]
    default_branch = event.get("repository", {}).get("default_branch")
    if not isinstance(default_branch, str):
        raise RuntimeError("Workflow event is missing the repository default branch")

    comments = list_comments(repo, pr["number"])
    reason = skip_reason(
        run["head_branch"],
        pr["base"]["ref"],
        default_branch,
        comments,
        run["head_sha"],
    )
    if reason:
        print(f"Skipped: {reason}")
        return 0

    try:
        log_text = gh("run", "view", str(run["id"]), "--repo", repo, "--log-failed")
    except RuntimeError as error:
        print(f"Could not read failed logs; proceeding with failure metadata only: {error}")
        log_text = ""

    failure = Failure(
        repo=repo,
        pr_number=pr["number"],
        head_branch=run["head_branch"],
        head_sha=run["head_sha"],
        run_url=run["html_url"],
        failed_steps=tuple(failed_steps(repo, run["id"])),
        key_lines=tuple(extract_key_lines(log_text)),
    )
    prompt = build_prompt(failure)
    task_url = None
    token = os.environ.get("COPILOT_AGENT_TOKEN", "")
    if token:
        try:
            task = start_copilot_task(repo, token, prompt, failure.head_branch)
            task_url = task.get("html_url") or task.get("url")
            print(f"Started Copilot task {task.get('id')} ({task.get('state')})")
        except (urllib.error.URLError, TimeoutError, ValueError, RuntimeError) as error:
            print(f"Could not start Copilot task; posting manual prompt instead: {error}")

    comment = build_comment(failure, prompt, task_url)
    gh(
        "pr",
        "comment",
        str(failure.pr_number),
        "--repo",
        repo,
        "--body-file",
        "-",
        stdin=comment,
    )
    print(f"Commented on PR #{failure.pr_number}")

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as summary_file:
            summary_file.write(comment + "\n")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"CI fixer failed: {error}", file=sys.stderr)
        sys.exit(1)
