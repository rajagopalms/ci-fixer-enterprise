# CI Fixer

A GitHub Actions starter that turns eligible CI failures into a bounded coding-agent task or a
human-pasteable prompt. It proposes changes as pull requests; it never merges them.

> **Status: hardened starter, not production-certified.** Review the threat model, deployment
> guide, token permissions, and organization policy before enabling this in a real repository.
> Run the pilot in dry-run mode first.

## Architecture

```text
CI workflow fails on a pull request
  -> trusted workflow_run job checks the kill switch and event eligibility
  -> fixer re-reads the PR: open, same repository, still at the failing commit, not opted out
  -> repeat proposals are limited using only the fixer's own comments
  -> failed steps and a small set of useful log lines are collected within fixed bounds
  -> secret-shaped values are masked; untrusted text is rendered as code
  -> Copilot task is started, or a prompt is posted as a fallback (or nothing, in dry-run mode)
  -> agent proposes a change in a separate pull request
  -> normal CI and required human review remain the merge gate
```

The workflow and fixer run from the default branch, not from the pull request's code. The fixer
does not check out or execute PR code, and installs nothing in the job that holds credentials.
Logs and repository content are untrusted input. Redaction is best-effort and is not a substitute
for secret scanning or data-loss-prevention controls.

## Enterprise controls at a glance

| Area | Control |
| --- | --- |
| Least privilege | `permissions: {}` by default; job-level grants only; no persisted git credentials |
| Supply chain | Actions pinned to verified SHAs; no package installs in the privileged job; Dependabot with cooldown; zizmor in CI |
| Abuse resistance | Forged-marker protection, stale-commit and closed-PR skips, per-PR cap, opt-out label, per-branch serialization |
| Output safety | Masking before truncation; code-span/fence rendering of untrusted text; task-link allowlist; size caps |
| Operations | Kill switch, dry-run mode, structured outcome log, error annotations, runbook |
| Quality gates | Lint (including bandit-style `S` rules), format, tests with a 90% coverage gate, package-install check |
| Governance | CODEOWNERS template, PR template with safety checklist, human review required |

## Repository map

| Path | Responsibility |
| --- | --- |
| `.github/workflows/ci.yml` | Lint, format, tests with coverage, workflow audit, package check |
| `.github/workflows/ci-fixer.yml` | Trusted failure-event entry point, kill switch, and minimal GitHub permissions |
| `.github/workflows/copilot-setup-steps.yml` | Copilot cloud-agent Python setup |
| `.github/skills/ci-failure-fix/SKILL.md` | Procedure for diagnosing, fixing, and verifying a CI failure |
| `.github/dependabot.yml` | Reviewed weekly updates for action pins and development tools |
| `.github/CODEOWNERS` | Ownership template for security-sensitive paths |
| `src/ci_fixer/core.py` | Pure policy, settings, log filtering, redaction, and rendering functions |
| `src/ci_fixer/runner.py` | GitHub CLI/API orchestration and structured outcome logging |
| `tests/` | Offline tests for policy, redaction, rendering, and orchestration |
| `docs/agentic-ai-architecture.md` | End-to-end flow, component responsibilities, and trust boundaries |
| `docs/configuration.md` | Variables, secret, limits, and outcome-log format |
| `docs/threat-model.md` | Trust boundaries, threats, and mitigations |
| `docs/supply-chain.md` | Action pins, dependency policy, and update process |
| `docs/deployment.md` | Setup, pilot, promotion, and rollback checklist |
| `docs/operations-runbook.md` | Triage and recovery guidance |

## Configure

1. Protect the default branch with required CI checks, pull-request review, and no bypass for the
   fixer identity. Keep auto-merge disabled.
2. Fill in `.github/CODEOWNERS` and require code-owner review.
3. Configure the `CI` workflow's `checks` job as a required check.
4. Start with the repository variable `CI_FIXER_DRY_RUN=true`. See the
   [configuration reference](docs/configuration.md) for all settings.
5. For automatic task creation, add `COPILOT_AGENT_TOKEN` as an organization or environment
   secret. Use an organization-approved credential with only the permissions required by the
   Copilot agent tasks API. Do not copy tokens into files or logs.
6. Without that secret, the fixer posts a prompt for a person to submit manually.
7. Approve agent-created workflow runs only under your organization's policy, then review the diff,
   test results, and provenance before merging.
8. To stop the fixer at any time, set the variable `CI_FIXER_ENABLED=false`.

See the [agentic AI architecture](docs/agentic-ai-architecture.md), [deployment guide](docs/deployment.md),
and [threat model](docs/threat-model.md) before enabling the workflow.

## Local checks

```powershell
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m ruff format --check .
python -m pytest -v
zizmor --offline .github
python -m pip install --no-deps .
```

`pytest` enforces a 90% branch-coverage floor via `pyproject.toml`.

The repository currently has no license file. Decide licensing with the repository owner and legal
team before permitting reuse.
