# Deployment guide

This is a deployment checklist, not a claim that the starter is production-certified.

## Before installation

- Confirm Copilot agent tasks and the required credential are approved and available in your
  organization.
- Decide which repositories and CI failure types are in scope.
- Review the threat model, log-sharing policy, data residency requirements, and audit requirements.
- Have security/legal teams decide the repository's license before permitting reuse.

## Configure the repository

1. Set the default branch to `main`, or update workflow assumptions for your chosen default branch.
2. Add and require the `checks` job for pull requests.
3. Require code-owner review for `.github/`, `src/ci_fixer/`, and security policy changes.
4. Disable auto-merge and configure branch rules so the agent cannot bypass checks or review.
5. Pin workflow actions to verified full commit SHAs. Establish an owner and cadence for updates.
6. Add `COPILOT_AGENT_TOKEN` only if automatic task creation is approved. Otherwise, leave it unset:
   the workflow posts a manual prompt.
7. Approve workflow runs triggered by agent-created PRs only under your normal review policy.

## Pilot

- Start with a low-risk repository and synthetic or non-sensitive failures.
- Verify that the workflow only runs for intended same-repository pull requests.
- Test repeated-run suppression, log redaction, manual fallback, API failure, and human review.
- Confirm every agent proposal runs required checks and cannot merge automatically.
- Monitor task volume, failed reproductions, false redactions, and review outcomes.

## Promote to wider use

Expand only after security, platform, and repository owners approve the pilot and close any
organization-specific gaps. Reassess access and data handling whenever workflows, permissions, or
agent capabilities change.
