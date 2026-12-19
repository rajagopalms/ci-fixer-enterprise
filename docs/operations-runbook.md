# Operations runbook

## A failure did not produce a proposal

1. Check the CI fixer workflow run and its job condition.
2. Confirm the original run was a failed `pull_request` run for a branch in this repository.
3. Check whether the branch, base branch, commit, or proposal-count policy caused a skip.
4. Verify the fixer workflow ran from the protected default branch.

## Copilot task did not start

1. Confirm `COPILOT_AGENT_TOKEN` is configured only in the intended environment.
2. Check the task API's HTTP response and organization entitlement/permission configuration.
3. The expected fallback is a comment containing a manual prompt. Do not paste credentials into
   issues or logs when troubleshooting.

## Suspected sensitive data in a prompt or comment

1. Treat it as a potential data exposure; preserve the relevant run and comment identifiers.
2. Follow the organization's incident response and credential rotation procedures.
3. Restrict or remove exposed content using approved repository processes.
4. Review the log source and update filtering/redaction tests before re-enabling automation.

## Agent proposal is unsafe or incorrect

Do not merge it. Close or request changes on the proposal, preserve required checks, and report
recurring failure modes to the fixer owner. Never disable branch protection to unblock the agent.
