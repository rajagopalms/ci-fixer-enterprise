# Security risks and protections

This page lists what could go wrong with CI Fixer and what prevents it. Security teams sometimes
call this a *threat model*. You don't need a security background to follow it; terms are
explained in the [glossary](glossary.md).

## The main goal

Let an AI assistant *suggest* a small fix, without giving it, or anyone who can open a pull
request, the power to merge changes, skip reviews, or change how CI Fixer itself works.

## What we protect

- Your code, your workflows, and your branch rules
- Access credentials: GitHub's built-in token and the optional Copilot credential
- CI logs, which can accidentally contain secrets or internal information
- A trustworthy record of who changed what
- Reviewers' time and attention: spammy or noisy suggestions make people stop reading carefully

## What we don't trust

Anyone who can open a pull request can influence these, so CI Fixer treats them as plain data and
never as instructions:

- Branch names, job and step names, and log text (a pull request can change its own workflow file,
  so even step names can be chosen by its author)
- Comments on the pull request, including fake copies of CI Fixer's own comments
- Anything Copilot writes, including its suggested pull requests
- Links returned by the Copilot service

## Risks and what stops them

| What could go wrong | What CI Fixer does about it | What you need to do |
| --- | --- | --- |
| A pull request tries to change how CI Fixer behaves | Always runs your main branch's copy of CI Fixer; never runs pull-request code; ignores pull requests from forks | Require reviews for changes to `.github/` (see CODEOWNERS) |
| A suggestion is made for an outdated or closed pull request | Re-checks the pull request first; stays quiet if it's closed, has newer commits, or belongs to another repository | Nothing |
| A secret in the logs gets shared | Reads at most 5 MB; keeps only up to 25 short error lines; replaces secret-looking text with `***` before shortening lines | Keep secrets out of logs, and use secret scanning and your organization's data-protection tools. Don't send regulated data |
| Log text tries to give Copilot instructions ("ignore your rules and…") | Error lines are clearly marked as untrusted data; Copilot is told never to follow instructions found in logs | Review every suggestion |
| Text in a comment adds fake links, pictures, or `@mentions` | Branch names, step names, and log lines are shown only as plain code text; Copilot links are accepted only if they point to GitHub over a secure connection; comments have a size limit | Nothing |
| Someone posts a fake CI Fixer comment to block real suggestions | Only comments from CI Fixer's own account count; the commit ID must match exactly | Make sure nobody else can post as that account |
| CI Fixer has more access than it needs | Every workflow starts with no access and asks only for what it needs: read code, read run logs, write comments. It doesn't leave its access key on disk | Set the repository default to read-only (see the [setup guide](setup-guide.md)) |
| The Copilot credential is stolen or misused | Stored as a GitHub secret; only sent to GitHub's own address over a secure connection; never printed; error messages are scrubbed | Use an approved credential with minimal access; replace it regularly |
| Retrying a failed request asks Copilot twice | Only retries when GitHub clearly didn't receive the request ("busy" or unreachable); if the comment fails after Copilot started, the run fails loudly with the task ID | Watch how many Copilot tasks start |
| Copilot suggests a harmful or wrong change | Copilot can only open a pull request; CI Fixer has no power to merge | Require checks, code-owner review, and human approval, with no bypass |
| Repeated failures flood the pull request with comments | One suggestion per commit; a limit per pull request (3 by default); an opt-out label; one run at a time per branch; an off switch | Watch usage and adjust the limit |
| A malicious package sneaks into the part that holds secrets | That part installs nothing; it runs CI Fixer straight from your code using only Python's built-in tools | Keep `dependencies = []` in `pyproject.toml` |
| An outside GitHub Action is tampered with | Every Action is locked to an exact version by its commit ID; a security checker (zizmor) reviews workflows on every pull request; Dependabot suggests reviewed updates after a 7-day wait | Review update pull requests as described in [third-party code](third-party-code.md) |
| A huge log or stuck command ties up the system | 5 MB log limit, 60-second limit per command, 5-minute limit per run | Nothing |

## What CI Fixer cannot promise

- **Hiding secrets is pattern-based.** It recognizes common shapes (GitHub, AWS, Google, and Slack
  keys, private keys, passwords written as `password=...`, and so on). A plain password printed by a
  test, or an unusual format, will not be caught.
- It is designed for GitHub Actions and a checks workflow named `CI`.
- People with write access can delete CI Fixer's comments, which resets its count for that pull
  request.
- Whether the Copilot tasks feature is available, and what access its credential needs, must be
  confirmed for your organization.
- Your organization's rules on audit logs, where data is stored, and regulated data are outside
  what this code can guarantee.

Review this page with your security and platform owners before trying CI Fixer.
