# Threat model

This starter runs after a CI workflow fails and sends bounded failure context to a coding agent.
The main security objective is to let an agent propose a small change without granting it authority
to merge, bypass policy, or modify the trusted orchestration workflow.

## Assets

- Repository source, workflows, and branch-protection policy
- GitHub credentials and the Copilot agent-task credential
- CI logs, which may contain secrets or internal information
- Integrity of proposed changes and audit trail
- Reviewer attention (spam and noisy proposals erode the human gate)

## Untrusted inputs

Everything below can be influenced by a pull-request author and is handled as data, never as
instructions or Markdown structure:

- Branch names, job and step names (the PR's own `ci.yml` defines them), and log text
- PR comments, including text that imitates the fixer's marker
- Agent output and agent-proposed pull requests
- Values returned by the Copilot tasks API, such as task links

## Trust boundaries and threats

| Boundary | Threat | Starter mitigation | Required deployment control |
| --- | --- | --- | --- |
| Pull request to `workflow_run` | Untrusted PR content attempts to alter the fixer | Job requires a same-repository PR; checks out the default branch; never executes PR code | Keep the fixer workflow protected; require code-owner review for `.github/` |
| Pull request to `workflow_run` | Stale or closed PR receives a proposal | Re-reads the PR from the API and skips if it is closed, its head moved past the failing commit, or its head/base is in another repository | None beyond keeping the check |
| CI logs to prompt | Secret exposure | Reads at most 5 MiB; selects ≤25 key lines of ≤300 chars; masks common token shapes, URL credentials, and secret-like assignments **before** truncation | Use approved log retention, secret scanning, and DLP; do not send regulated data |
| CI logs to prompt | Instruction injection | Logs are fenced and labeled as untrusted data in the prompt; agent instructions say to ignore embedded instructions | Human review of every proposal |
| Untrusted text to PR comment | Markdown/HTML injection, fence break-out, `@mention` spam, phishing links | Branch and step names rendered as code spans; logs and prompt in fences longer than any backtick run inside; task links accepted only if HTTPS on the GitHub host; comment size capped | None beyond keeping the tests |
| PR comments to policy | Forged marker comments suppress proposals or use up the proposal cap | Only marker comments authored by the workflow identity (`CI_FIXER_BOT_LOGIN`) count; SHA match is exact | Restrict who can impersonate the bot identity |
| Workflow to GitHub | Excessive authority from `GITHUB_TOKEN` | Workflow-level `permissions: {}`; job requests only contents read, actions read, pull-requests write; no persisted git credentials | Review exact API needs; enforce org policy and protected branches |
| Workflow to Copilot API | Credential theft or misuse | Read from a secret; sent only over HTTPS to `GITHUB_API_URL`; never printed; error output masked | Organization-approved, narrowly scoped credential, ideally in a protected environment; rotate and audit it |
| Workflow to Copilot API | Duplicate tasks from retries | Retries only on 429/503 and connection failures, never on timeouts or other 5xx; a task whose comment fails is reported with its ID | Monitor task volume |
| Agent to repository | Malicious or incorrect code change | Agent is asked to open a PR; no merge permission is granted by this workflow | Require CI, code-owner review, and human approval; prevent bypass |
| Repeated failures | Runaway task creation or comment spam | Same-commit check, configurable per-PR cap, opt-out label, per-branch serialization, kill switch | Monitor usage and tune caps to organization policy |
| Package index to privileged job | Malicious dependency reaches the credential-holding job | Fixer job installs nothing; runs from default-branch source using the standard library only | Keep `dependencies = []`; review any change to that |
| Third-party workflow actions | Compromised or moved action tag | All actions pinned to verified full commit SHAs; zizmor audits workflows in CI; Dependabot proposes reviewed updates with a cooldown | Review pin updates per [supply-chain controls](supply-chain.md) |
| Resource exhaustion | Huge logs or hung commands stall the job | 5 MiB log cap, 60 s `gh` timeout with watchdog, 5-minute job timeout | None |

## Known limitations

- Pattern-based redaction is not comprehensive secret detection. Novel or unstructured secrets
  (for example, a bare password printed by a test) will not be caught.
- The starter is designed for GitHub Actions and a CI workflow named `CI`.
- Users with write access can delete fixer comments, which resets the proposal count for that PR.
- The Copilot task API, token permissions, and organization availability must be verified for the
  target tenant.
- Repository rules, audit export, data residency, and regulated-data requirements are outside this
  code's guarantees.

Review this document with security and platform owners before pilot deployment.
