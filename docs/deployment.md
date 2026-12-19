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
3. Fill in `.github/CODEOWNERS` with real teams and enable **Require review from Code Owners**.
   At minimum cover `.github/`, `src/ci_fixer/`, `AGENTS.md`, and the security documents.
4. Disable auto-merge and configure branch rules or rulesets so neither the agent nor the
   workflow identity can bypass checks or review.
5. Confirm the actions are pinned to the SHAs recorded in [supply-chain controls](supply-chain.md)
   and that Dependabot is enabled. Assign an owner for reviewing pin updates.
6. Set **Settings → Actions → General → Workflow permissions** to read-only by default. The
   workflows request their own job-level permissions.
7. Set `CI_FIXER_DRY_RUN=true` as a repository variable for the pilot (see
   [configuration](configuration.md)).
8. Add `COPILOT_AGENT_TOKEN` only if automatic task creation is approved. Otherwise leave it unset:
   the workflow posts a manual prompt. Prefer an organization secret scoped to the selected
   repositories, or an environment secret with protection rules (add `environment:` to the job).
9. Approve workflow runs triggered by agent-created PRs only under your normal review policy.

## Pilot

- Start with a low-risk repository and synthetic or non-sensitive failures.
- Run in dry-run mode first and inspect the rendered proposal in the job summary.
- Verify that the workflow only runs for intended same-repository pull requests.
- Test repeated-run suppression, stale-commit skips, the opt-out label, log redaction, the manual
  fallback, API failure, and the `CI_FIXER_ENABLED=false` kill switch.
- Confirm every agent proposal runs required checks and cannot merge automatically.
- Collect the `ci_fixer_outcome` JSON lines from workflow logs and monitor task volume, skip
  reasons, failed reproductions, false redactions, and review outcomes.

## Promote to wider use

Turn off dry-run only after the pilot review. Expand only after security, platform, and repository
owners approve the pilot and close any organization-specific gaps. Reassess access and data
handling whenever workflows, permissions, or agent capabilities change.

## Rollback

Set the `CI_FIXER_ENABLED` variable to `false` at repository or organization scope. This stops all
proposals at the next run without a code change. Remove `COPILOT_AGENT_TOKEN` to stop automatic
task creation while keeping manual prompts.
