# Threat model

This starter runs after a CI workflow fails and sends bounded failure context to a coding agent.
The main security objective is to let an agent propose a small change without granting it authority
to merge, bypass policy, or modify the trusted orchestration workflow.

## Assets

- Repository source, workflows, and branch-protection policy
- GitHub credentials and the Copilot agent-task credential
- CI logs, which may contain secrets or internal information
- Integrity of proposed changes and audit trail

## Trust boundaries and threats

| Boundary | Threat | Starter mitigation | Required deployment control |
| --- | --- | --- | --- |
| Pull request to `workflow_run` | Untrusted PR content attempts to alter the fixer | Job checks same-repository PRs; workflow checks out the default branch | Keep fixer workflow protected; review workflow changes; verify event context |
| CI logs to prompt | Secret exposure or instruction injection in log text | Selects key lines, bounds count/length, masks common token shapes, labels logs untrusted | Use approved log retention and DLP controls; do not send regulated data |
| Workflow to GitHub | Excessive authority from `GITHUB_TOKEN` | Declares only contents read, actions read, and pull-request write | Review exact API needs; enforce org policy and protected branches |
| Workflow to Copilot API | Credential theft or misuse | Credential is read from a secret and not intentionally printed | Use an organization-approved credential; rotate and audit it; avoid broad scopes |
| Agent to repository | Malicious or incorrect code change | Agent is asked to open a PR; no merge permission is granted by this workflow | Require CI, code-owner review, and human approval; prevent bypass |
| Repeated failures | Runaway task creation or comment spam | Same-commit check and per-PR proposal cap | Monitor usage and tune caps to organization policy |
| Third-party workflow actions | Compromised or moved action tag | No immutable pin is included in this starter | Pin verified full commit SHAs and maintain a controlled update process |

## Known limitations

- Pattern-based redaction is not comprehensive secret detection.
- The starter is designed for GitHub Actions and a CI workflow named `CI`.
- The Copilot task API, token permissions, and organization availability must be verified for the
  target tenant.
- Repository rules, audit export, data residency, and regulated-data requirements are outside this
  code's guarantees.

Review this document with security and platform owners before pilot deployment.
