# CI Fixer

A GitHub Actions starter that turns eligible CI failures into a bounded coding-agent task or a
human-pasteable prompt. It proposes changes as pull requests; it never merges them.

> **Status: starter, not production-certified.** Review the threat model, deployment guide, token
> permissions, organization policy, and workflow action pinning before enabling this in a real
> repository.

## Architecture

```text
CI workflow fails on a pull request
  -> trusted workflow_run workflow checks event eligibility
  -> fixer collects failed steps and a small set of useful log lines
  -> secret-shaped values are masked and repeat proposals are limited
  -> Copilot task is started, or a prompt is posted as a fallback
  -> agent proposes a change in a separate pull request
  -> normal CI and required human review remain the merge gate
```

The workflow and fixer run from the default branch, not from the pull request's code. The fixer
does not check out or execute PR code. Logs and repository content are untrusted input. Redaction
is best-effort and is not a substitute for secret scanning or data-loss-prevention controls.

## Repository map

| Path | Responsibility |
| --- | --- |
| `.github/workflows/ci.yml` | Lint, format, and unit tests |
| `.github/workflows/ci-fixer.yml` | Trusted failure-event entry point and minimal GitHub permissions |
| `.github/workflows/copilot-setup-steps.yml` | Copilot cloud-agent Python setup |
| `.github/skills/ci-failure-fix/SKILL.md` | Procedure for diagnosing, fixing, and verifying a CI failure |
| `src/ci_fixer/core.py` | Pure policy, log filtering, redaction, and prompt-building functions |
| `src/ci_fixer/runner.py` | GitHub CLI/API orchestration |
| `tests/` | Offline tests for policy and prompt behavior |
| `docs/agentic-ai-architecture.md` | End-to-end flow, component responsibilities, and trust boundaries |
| `docs/threat-model.md` | Trust boundaries, threats, and mitigations |
| `docs/deployment.md` | Setup and pre-production deployment checklist |
| `docs/operations-runbook.md` | Triage and recovery guidance |

## Configure

1. Protect the default branch with required CI checks, pull-request review, and no bypass for the
   fixer identity. Keep auto-merge disabled.
2. Review and pin every third-party workflow action to a verified full commit SHA before production
   use. Establish an update process for those pins.
3. Configure the `CI` workflow as a required check.
4. For automatic task creation, add `COPILOT_AGENT_TOKEN` as a repository or organization secret.
   Use an organization-approved credential with only the permissions required by the Copilot agent
   tasks API. Do not copy tokens into files or logs.
5. Without that secret, the fixer posts a prompt for a person to submit manually.
6. Approve agent-created workflow runs only under your organization's policy, then review the diff,
   test results, and provenance before merging.

See the [agentic AI architecture](docs/agentic-ai-architecture.md), [deployment guide](docs/deployment.md),
and [threat model](docs/threat-model.md) before enabling the workflow.

## Local checks

```powershell
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m ruff format --check .
python -m pytest -v
```

The repository currently has no license file. Decide licensing with the repository owner and legal
team before permitting reuse.
