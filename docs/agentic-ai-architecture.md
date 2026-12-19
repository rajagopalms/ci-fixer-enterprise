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
sequenceDiagram
    actor Developer
    participant PR as Feature pull request
    participant CI as CI workflow
    participant Fixer as Trusted fixer workflow
    participant Script as Python fixer
    participant Copilot as Copilot coding agent
    actor Reviewer

    Developer->>PR: Push change
    PR->>CI: Run lint, format, tests
    CI-->>Fixer: workflow_run completed
    Fixer->>Fixer: Check failed run, PR event, same-repository source
    Fixer->>Script: Checkout default branch and run fixer
    Script->>Script: Check base branch, fix branch, prior proposals
    Script->>Script: Read failed steps and select bounded log lines
    Script->>Script: Mask common token-shaped strings; build task prompt
    alt COPILOT_AGENT_TOKEN configured
        Script->>Copilot: Start agent task through GitHub API
        Copilot-->>PR: Propose a separate fix pull request
        Script-->>PR: Comment with task link and selected evidence
    else no token or task API unavailable
        Script-->>PR: Comment with a prompt for a person to submit
        Developer->>Copilot: Submit the prompt manually
        Copilot-->>PR: Propose a separate fix pull request
    end
    PR->>CI: Run checks on proposed change
    Reviewer->>PR: Review diff, checks, and risk
    Reviewer->>PR: Merge only if approved
```

## Components and responsibilities

| Component | Responsibility |
| --- | --- |
| `.github/workflows/ci.yml` | Runs the repository's lint, format, and test checks |
| `.github/workflows/ci-fixer.yml` | Listens for completed CI runs and gates the fixer job to eligible failures |
| `src/ci_fixer/runner.py` | Reads the GitHub event, checks proposal policy, calls `gh`, optionally calls the Copilot tasks API, and comments on the PR |
| `src/ci_fixer/core.py` | Contains deterministic helpers for log selection, masking, skip rules, prompt creation, and comments |
| `.github/skills/ci-failure-fix/SKILL.md` | Gives the coding agent a task-specific procedure for reproducing, fixing, and reporting a failure |
| `AGENTS.md` | Gives coding agents repository-wide boundaries and validation commands |
| `tests/test_core.py` | Tests the deterministic policy and prompt behavior without contacting GitHub or Copilot |

## Trust boundaries and controls

1. **Pull request to workflow:** the fixer uses the `workflow_run` event and explicitly checks out
   the default branch. It does not check out or execute the pull request's source code in the fixer
   job. The workflow condition excludes runs from forks.
2. **Logs to prompt:** logs may contain untrusted instructions or sensitive values. The fixer selects
   a bounded number of relevant lines, truncates their length, masks some common token formats, and
   labels them as untrusted data in the prompt. Pattern masking is best-effort, not a guarantee.
3. **Workflow to GitHub:** the workflow declares `contents: read`, `actions: read`, and
   `pull-requests: write`. Review these permissions and branch protections in the target
   organization before deployment.
4. **Workflow to Copilot:** automatic task creation is optional and requires
   `COPILOT_AGENT_TOKEN`. Without it, the fixer posts a manual prompt. Confirm the API, credential
   scope, and agent entitlement with the organization before configuring the secret.
5. **Agent to code:** the agent's output is a proposal, not a trusted deployment. Required CI,
   protected branches, and human review must apply to the proposed PR as they do to other changes.

## Proposal loop prevention

The fixer skips a run when the branch already uses the `ci-fix/` prefix, the PR targets a branch
other than the repository's default branch, the same commit already has a fixer comment, or the PR
has reached the configured proposal limit. The agent's proposed PR targets the original feature
branch, so the fixer does not recursively try to fix its own proposal.

## Modes of operation

- **Automatic task:** set `COPILOT_AGENT_TOKEN` as a GitHub Actions secret after validating the
  approved permissions and availability. The fixer starts a task and comments with its link.
- **Manual prompt:** leave the secret unset. The fixer comments with a prompt for a person to submit
  to Copilot. This avoids automatic task creation but still sends no prompt until a person chooses
  to submit it.

## Important limitations

- The example is GitHub Actions-specific and expects a workflow named `CI`.
- It handles the first pull request associated with the workflow run.
- Fork pull requests are excluded by the workflow condition.
- Log filtering and token-shape masking are heuristic; they do not ensure logs are free of secrets
  or sensitive business data.
- The starter's workflow action references must be pinned to verified full commit SHAs before
  production use.
- Availability and permissions for the Copilot agent tasks API depend on the organization's
  GitHub plan and policy.

For rollout controls and setup steps, see [deployment](deployment.md). For security assumptions and
threats, see the [threat model](threat-model.md).
