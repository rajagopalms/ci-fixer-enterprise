# Settings

Every setting is optional. CI Fixer works out of the box with sensible defaults.

## How to change a setting

1. Open your repository on GitHub.
2. Go to **Settings → Secrets and variables → Actions**.
3. Choose the **Variables** tab (or **Secrets** for the Copilot credential).
4. Select **New repository variable**, enter the name and value, and save.

Variables can also be set for a whole organization, so many repositories share them. If a value
is invalid (for example, `maybe` instead of `true`), CI Fixer stops and shows a clear error rather
than guessing.

## Variables

| Name | What it does | Default | Example |
| --- | --- | --- | --- |
| `CI_FIXER_ENABLED` | The off switch. Set to `false` to stop CI Fixer completely | on | `false` |
| `CI_FIXER_DRY_RUN` | Practice mode: write the suggestion to the run's summary page only, with no comment and no Copilot | `false` | `true` |
| `CI_FIXER_MAX_PROPOSALS` | The most suggestions CI Fixer will make on one pull request (1 to 20) | `3` | `5` |
| `CI_FIXER_OPT_OUT_LABEL` | Pull requests with this label are left alone | `ci-fixer-skip` | `no-bot` |
| `CI_FIXER_SKIP_DRAFTS` | Set to `true` to leave draft pull requests alone | `false` | `true` |
| `CI_FIXER_BOT_LOGIN` | The account CI Fixer comments as. Only change this if you run CI Fixer as a GitHub App | `github-actions[bot]` | `my-app[bot]` |

For yes/no settings you can use `true`/`false`, `yes`/`no`, `on`/`off`, or `1`/`0`.

## Secret

| Name | What it does |
| --- | --- |
| `COPILOT_AGENT_TOKEN` | Optional. Lets CI Fixer ask Copilot for a fix automatically. Without it, CI Fixer posts a ready-to-copy request for a person instead. Ask your GitHub administrator which credential to use, and give it only the access it needs. |

## Things GitHub provides automatically

CI Fixer reads a few values that GitHub sets for every workflow run, such as the repository name
and the addresses of GitHub's website and API. You don't need to set these. They also make CI
Fixer work on GitHub Enterprise Cloud with data residency (addresses ending in `ghe.com`).

## Built-in limits

These limits keep CI Fixer quick and predictable. They are set in the code (`core.py` and
`runner.py`); changing them needs a code review.

| Limit | Value |
| --- | --- |
| Amount of failure log read | 5 MB |
| Error lines kept | 25, each up to 300 characters |
| Failed steps listed | 20, each up to 200 characters |
| Comment length | 60,000 characters |
| Wait for each GitHub command | 60 seconds |
| Attempts to start Copilot | 3 (it only retries when GitHub says "busy, try again" or can't be reached) |
| Total running time | 5 minutes |

## The result line

Every run ends with one line in its log that records what happened. It is written in JSON, a
format that log tools can read automatically:

```json
{"event": "ci_fixer_outcome", "version": "0.2.0", "status": "skipped",
 "detail": "PR #12 head moved to 1a2b3c4; failed run is for stale commit 9f8e7d6",
 "pr_number": 12, "head_sha": "9f8e7d6...", "run_id": 99, "task_id": null}
```

What each `status` means:

| Status | Meaning |
| --- | --- |
| `skipped` | CI Fixer decided not to act. `detail` says why |
| `dry_run` | Practice mode: the suggestion is on the run's summary page |
| `prompt_posted` | A comment with a ready-to-copy request was posted |
| `task_started` | Copilot was asked automatically; `task_id` identifies the request |
| `error` | Something went wrong. The run also shows a red error message explaining it |
