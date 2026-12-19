# Security policy

## Reporting a vulnerability

Do not open a public issue containing credentials, private logs, or a suspected exploitable
vulnerability. Use GitHub's private vulnerability reporting for this repository if it is enabled,
or contact the repository owner through an approved private channel.

Include a concise impact description and reproduction details that do not expose real secrets or
customer data.

## Operational security

- Never put credentials, customer data, or sensitive internal logs in prompts or fixtures.
- Treat workflow logs, PR content, and agent output as untrusted.
- Keep workflow permissions and agent credentials least-privileged.
- Require normal CI and human review; do not enable automatic merging.
- Report suspected secret exposure immediately through the organization's incident process.
