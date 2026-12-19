# Configuration reference

All settings are optional. They are set as GitHub Actions **variables** (repository, organization,
or environment scope) and the one credential as a **secret**. An unset or empty variable uses the
default. An invalid value stops the fixer with an error annotation instead of silently guessing.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `CI_FIXER_ENABLED` | enabled | Kill switch. Set to `false` to skip the fixer job entirely. Evaluated in the workflow `if:` condition, so no code runs. |
| `CI_FIXER_DRY_RUN` | `false` | When `true`, render the proposal to the job summary only: no PR comment, no agent task. Use for pilots. |
| `CI_FIXER_MAX_PROPOSALS` | `3` | Maximum fixer proposals per pull request (1–20). |
| `CI_FIXER_OPT_OUT_LABEL` | `ci-fixer-skip` | Pull requests carrying this label are skipped. |
| `CI_FIXER_SKIP_DRAFTS` | `false` | When `true`, draft pull requests are skipped. |
| `CI_FIXER_BOT_LOGIN` | `github-actions[bot]` | The identity whose marker comments count as earlier proposals. Change it only if the workflow posts as a GitHub App. |

Boolean values accept `true/false`, `yes/no`, `on/off`, or `1/0`.

## Secret

| Secret | Purpose |
| --- | --- |
| `COPILOT_AGENT_TOKEN` | Optional. Enables automatic Copilot task creation. Without it, the fixer posts a paste-ready prompt. Store it as an environment or organization secret limited to the repositories in scope; see [deployment](deployment.md). |

## Values supplied by GitHub Actions

The runner reads these standard variables; they need no configuration:

- `GITHUB_REPOSITORY`, `GITHUB_EVENT_PATH`, `GITHUB_STEP_SUMMARY`
- `GITHUB_API_URL` and `GITHUB_SERVER_URL`: the API endpoint and the allowed host for task links.
  These follow GitHub Enterprise Cloud with data residency (`*.ghe.com`) automatically.

## Fixed limits

These bounds are code constants in `src/ci_fixer/core.py` and `src/ci_fixer/runner.py`. Changing
them requires code review and updated tests.

| Limit | Value |
| --- | --- |
| Failed-log bytes read | 5 MiB |
| Selected log lines | 25, each at most 300 characters |
| Failed steps listed | 20, each at most 200 characters |
| PR comment size | 60,000 characters |
| `gh` command timeout | 60 seconds |
| Copilot API attempts | 3 (retries only on HTTP 429/503 and connection failures) |
| Job timeout | 5 minutes |

## Structured outcome log

Every run ends with one JSON line on standard output, for log ingestion and monitoring:

```json
{"event": "ci_fixer_outcome", "version": "0.2.0", "status": "skipped",
 "detail": "PR #12 head moved to 1a2b3c4; failed run is for stale commit 9f8e7d6",
 "pr_number": 12, "head_sha": "9f8e7d6...", "run_id": 99, "task_id": null}
```

`status` is one of `skipped`, `dry_run`, `task_started`, `prompt_posted`, or `error`. Errors also
produce a `::error` annotation on the workflow run.
