# Operations runbook

Each fixer run ends with a JSON `ci_fixer_outcome` line in the job log and a note in the job
summary. Start there: `status` and `detail` explain what happened. See
[configuration](configuration.md) for every setting mentioned below.

## Stop the fixer immediately

Set the repository or organization variable `CI_FIXER_ENABLED` to `false`. The job condition then
skips the fixer on every subsequent run. To keep manual prompts but stop automatic tasks, remove
the `COPILOT_AGENT_TOKEN` secret instead.

## A failure did not produce a proposal

1. Check the CI fixer workflow run. If the job was skipped, review its `if:` condition, including
   `CI_FIXER_ENABLED`.
2. Confirm the original run was a failed `pull_request` run for a branch in this repository.
3. Read the `detail` field of the outcome line. Common skip reasons:
   - the PR head moved past the failing commit (a newer run will be evaluated instead),
   - the PR is closed, a draft (with `CI_FIXER_SKIP_DRAFTS`), or carries the opt-out label,
   - the commit already has a proposal, or the per-PR cap was reached,
   - the branch is an agent `ci-fix/` branch, or the PR does not target the default branch.
4. If `status` is `dry_run`, the proposal is in the job summary by design.
5. Verify the fixer workflow ran from the protected default branch.

## The fixer job failed

The run shows a `CI fixer` error annotation with the masked cause. Typical causes are an invalid
`CI_FIXER_*` value, a GitHub API outage, or a `gh` timeout. Fix the configuration, then re-run the
failed CI fixer job.

## Copilot task did not start

1. Confirm `COPILOT_AGENT_TOKEN` is configured only in the intended scope.
2. Read the logged HTTP status and the `request id`. Provide the request ID to GitHub Support if
   needed. HTTP 401/403 usually means credential scope or entitlement; 429 and 503 are retried
   automatically up to three attempts.
3. The expected fallback is a comment containing a manual prompt. Do not paste credentials into
   issues or logs when troubleshooting.

## A task started but the PR comment failed

The job fails with "Copilot task … started but the PR comment failed". Without the marker comment,
a re-run will not know a task exists. Find and close the task (and any proposal PR) by its ID in
Copilot before re-running, to avoid duplicates.

## Suspected sensitive data in a prompt or comment

1. Set `CI_FIXER_ENABLED=false` to stop further exposure.
2. Treat it as a potential data exposure; preserve the relevant run and comment identifiers.
3. Follow the organization's incident response and credential rotation procedures.
4. Restrict or remove exposed content using approved repository processes.
5. Add the leaked shape to the redaction tests, extend the masking patterns, and get review before
   re-enabling automation.

## Agent proposal is unsafe or incorrect

Do not merge it. Close or request changes on the proposal, preserve required checks, and report
recurring failure modes to the fixer owner. Never disable branch protection to unblock the agent.
To stop proposals on one PR, apply the opt-out label (default `ci-fixer-skip`).
