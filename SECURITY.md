# Security policy

## Reporting a security problem

If you find a security problem, or think a secret has been exposed, **don't open a public issue**.
Use GitHub's private vulnerability reporting for this repository (the **Security** tab → **Report a
vulnerability**) if it is turned on. Otherwise, contact the repository owner through an approved
private channel.

Please include:

- what the problem is and what someone could do with it;
- steps to reproduce it, using made-up values rather than real secrets or customer data.

## Which versions get fixes

Only the latest version on the main branch receives security fixes.

## Stopping CI Fixer in an emergency

Set the repository or organization variable `CI_FIXER_ENABLED` to `false`. CI Fixer stops on the
next failed check. See [troubleshooting](docs/troubleshooting.md) for what to do next.

## Everyday security rules

- Never put passwords, keys, customer data, or sensitive internal logs into prompts, test data, or
  code.
- Treat workflow logs, pull-request content, and anything an AI assistant writes as untrusted.
- Give workflows and credentials only the access they need.
- Keep outside GitHub Actions locked to checked, exact versions (see
  [third-party code](docs/third-party-code.md)).
- Always require the normal checks and a human review. Never turn on automatic merging.
- Report any suspected secret exposure straight away through your organization's incident process.

For the full list of risks and protections, see [security risks](docs/security-risks.md).
