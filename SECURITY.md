# Security policy

## Reporting a vulnerability

Do not open a public issue containing credentials, private logs, or a suspected exploitable
vulnerability. Use GitHub's private vulnerability reporting for this repository if it is enabled,
or contact the repository owner through an approved private channel.

Include a concise impact description and reproduction details that do not expose real secrets or
customer data.

## Supported versions

Only the latest commit on the default branch receives security fixes.

## Emergency stop

Set the repository or organization variable `CI_FIXER_ENABLED` to `false` to stop all fixer
activity immediately. See the [operations runbook](docs/operations-runbook.md).

## Operational security

- Never put credentials, customer data, or sensitive internal logs in prompts or fixtures.
- Treat workflow logs, PR content, and agent output as untrusted.
- Keep workflow permissions and agent credentials least-privileged.
- Keep workflow actions pinned to verified commit SHAs ([supply-chain controls](docs/supply-chain.md)).
- Require normal CI and human review; do not enable automatic merging.
- Report suspected secret exposure immediately through the organization's incident process.
