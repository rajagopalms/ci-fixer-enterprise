# Agentic AI architecture

This document explains how the CI fixer works in this repository. It distinguishes ordinary
workflow automation from the coding agent and shows where human approval remains in control.

## What makes this agentic?

The GitHub Actions workflow and Python fixer are **automation**: they react to a failed run, check
eligibility, collect limited evidence, and construct a task. They do not reason about or repair
the application themselves.

The **coding agent** is the agentic component. Given a task and repository context, it can inspect
files, run commands, make a proposed change, and open a pull request. The workflow asks it to
propose a fix; it does not grant the fixer workflow authority to merge that fix. Required CI and
human review remain the merge gate.

## End-to-end flow

```mermaid
flowchart TD
    Dev[Developer pushes a change] --> PR[Feature pull request]
    PR --> CI[CI runs lint, format, tests, and workflow audit]
    CI -->|Failure| Trigger[GitHub workflow_run event]
    Trigger --> Gate{Kill switch on and failed run for a same-repository PR?}
    Gate -->|No| Stop[Fixer job is skipped]
    Gate -->|Yes| Runner[Trusted job checks out default branch and runs from source]
    Runner --> Fresh{PR open, head unchanged, not opted out?}
    Fresh -->|No| Skip[Log skip reason and exit]
    Fresh -->|Yes| Policy[Apply repeat-proposal rules using fixer-authored comments only]
    Policy -->|Ineligible| Skip
    Policy -->|Eligible| Evidence[Read bounded log, select key lines, mask secret shapes]
    Evidence --> Dry{Dry run?}
    Dry -->|Yes| Summary[Render proposal to job summary only]
    Dry -->|No| Mode{Copilot task token configured?}
    Mode -->|Yes| Task[Start Copilot task through GitHub API]
    Task --> Agent[Copilot coding agent investigates and proposes a fix]
    Mode -->|No or API unavailable| Prompt[Comment with a paste-ready prompt]
    Prompt --> HumanSubmit[Person chooses whether to submit prompt to Copilot]
    HumanSubmit --> Agent
    Agent --> FixPR[Agent opens a fix PR targeting the feature branch]
    FixPR --> Checks[Required CI checks run]
    Checks --> Review[Human reviews diff, checks, and risk]
    Review --> Merge[Human merges only if approved]
    Merge --> PR
```

## Components and responsibilities

| Component | Responsibility |
| --- | --- |
| `.github/workflows/ci.yml` | Runs lint, format, tests with a coverage gate, zizmor workflow audit, and a package-install check |
| `.github/workflows/ci-fixer.yml` | Listens for completed CI runs, applies the kill switch and eligibility gate, grants minimal job permissions |
| `src/ci_fixer/runner.py` | Reads the event, revalidates the PR, filters comments by author, reads bounded logs, calls `gh` and optionally the Copilot tasks API, posts the comment, and logs a structured outcome |
| `src/ci_fixer/core.py` | Deterministic, I/O-free helpers: settings parsing, log selection, masking, skip rules, Markdown-safe rendering, prompt and comment creation |
| `.github/skills/ci-failure-fix/SKILL.md` | Gives the coding agent a task-specific procedure for reproducing, fixing, and reporting a failure |
| `AGENTS.md` | Gives coding agents repository-wide boundaries and validation commands |
| `.github/dependabot.yml`, `.github/CODEOWNERS` | Reviewed dependency updates and ownership of security-sensitive paths |
| `tests/` | Offline tests for policy, redaction, rendering, orchestration, and the API client; no network access |

## Trust boundaries and controls

1. **Pull request to workflow:** the fixer uses the `workflow_run` event and explicitly checks out
   the default branch without persisted credentials. It never checks out or executes the pull
   request's code, and it installs nothing from a package index. The workflow condition excludes
   runs from forks, and the runner re-reads the PR to confirm it is open, in this repository, and
   still at the failing commit.
2. **Logs to prompt:** logs may contain untrusted instructions or sensitive values. The fixer reads
   at most 5 MiB, selects a bounded number of relevant lines, masks common token formats and
   secret-like assignments before truncating, and labels the lines as untrusted data in the
   prompt. Pattern masking is best-effort, not a guarantee.
3. **Untrusted text to comments:** branch names, step names, and log lines are rendered as code so
   they cannot add mentions, links, HTML, or escape their code fence. Task links are embedded only
   if they are HTTPS URLs on the GitHub host.
4. **Workflow to GitHub:** the workflow denies all permissions by default and the job requests only
   `contents: read`, `actions: read`, and `pull-requests: write`. Review these permissions and
   branch protections in the target organization before deployment.
5. **Workflow to Copilot:** automatic task creation is optional and requires
   `COPILOT_AGENT_TOKEN`. The credential is sent only over HTTPS to the configured GitHub API.
   Retries are limited to responses that mean the request was not processed, to avoid duplicate
   tasks. Without the credential, the fixer posts a manual prompt.
6. **Agent to code:** the agent's output is a proposal, not a trusted deployment. Required CI,
   protected branches, and human review must apply to the proposed PR as they do to other changes.

## Proposal loop prevention

The fixer skips a run when the branch already uses the `ci-fix/` prefix, the PR targets a branch
other than the repository's default branch, the same commit already has a fixer comment, or the PR
has reached the configured proposal limit. Only comments written by the fixer's own identity
count, so a forged marker cannot suppress or exhaust proposals. The agent's proposed PR targets the
original feature branch, so the fixer does not recursively try to fix its own proposal. Runs for
the same branch are serialized so concurrent failures cannot both pass the repeat check.

## Modes of operation

- **Disabled:** `CI_FIXER_ENABLED=false`. The job is skipped; nothing runs.
- **Dry run:** `CI_FIXER_DRY_RUN=true`. The proposal is rendered to the job summary only. Use it
  for pilots and for tuning log selection.
- **Automatic task:** set `COPILOT_AGENT_TOKEN` as a GitHub Actions secret after validating the
  approved permissions and availability. The fixer starts a task and comments with its link.
- **Manual prompt:** leave the secret unset. The fixer comments with a prompt for a person to submit
  to Copilot. No prompt is sent to an agent until a person chooses to submit it.

See the [configuration reference](configuration.md) for all settings.

## Observability

Each run emits one `ci_fixer_outcome` JSON line (status, reason, PR, commit, run, task ID, fixer
version) and writes a job-summary entry. Errors raise an `::error` workflow annotation with masked
details. Forward workflow logs to your log platform to monitor volume and skip reasons.

## Important limitations

- The example is GitHub Actions-specific and expects a workflow named `CI`.
- It handles the first linked pull request whose base is this repository.
- Fork pull requests are excluded by the workflow condition.
- Log filtering and token-shape masking are heuristic; they do not ensure logs are free of secrets
  or sensitive business data.
- Availability and permissions for the Copilot agent tasks API depend on the organization's
  GitHub plan and policy.

For rollout controls and setup steps, see [deployment](deployment.md). For security assumptions and
threats, see the [threat model](threat-model.md). For pins and dependencies, see
[supply-chain controls](supply-chain.md).
