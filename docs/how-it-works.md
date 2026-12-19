# How CI Fixer works

This page explains what happens from the moment a check fails to the moment a person reviews a
suggested fix. No prior knowledge is assumed; terms in **bold** are explained in the
[glossary](glossary.md).

## The short version

```mermaid
flowchart LR
    A[Checks fail on a pull request] --> B[CI Fixer reads the error]
    B --> C[Passwords and keys are hidden]
    C --> D[AI assistant suggests a fix]
    D --> E[A person reviews and decides]
```

That's all there is to it. The rest of this page fills in the details.

## Two separate parts

CI Fixer has two parts that are easy to mix up:

1. **The helper (not AI).** A small, predictable program that runs on GitHub's servers. It
   follows fixed rules: it notices the failure, decides whether to act, picks out the useful error
   lines, and writes the request. It never changes your code.
2. **The AI assistant (GitHub Copilot).** This is the part that "thinks". Given the request, it
   reads your code, tries to reproduce the error, makes a change, and opens a new pull request with
   its suggestion.

The helper can ask for a suggestion but cannot approve or merge one. Only a person can do that.

## Step by step

1. **A check fails.** Someone opens or updates a pull request. The **CI** workflow runs the tests
   and style checks, and one of them fails.
2. **CI Fixer starts.** GitHub notices the failed run and starts the **CI fixer** workflow. It
   always uses the copy of CI Fixer on your main branch, never the copy in the pull request, so a
   pull request cannot change how CI Fixer behaves.
3. **It double-checks the situation.** It looks at the pull request as it is *now* and stays quiet
   in the cases listed below.
4. **It collects the evidence.** It reads the failure log (up to 5 MB), keeps up to 25 lines that
   look like errors, and lists which steps failed.
5. **It hides secrets.** Anything shaped like a password, access key, or token becomes `***`.
6. **It asks for a fix.** Depending on your [settings](settings.md), it either asks Copilot
   directly, or posts a comment on the pull request containing a ready-to-copy request.
7. **Copilot suggests a fix** as a new pull request aimed at the original branch.
8. **A person reviews it.** The suggestion runs through the same checks and review as any other
   change. Nothing is merged unless a person approves and merges it.

## When CI Fixer stays quiet

CI Fixer deliberately does nothing when:

- it has been switched off (`CI_FIXER_ENABLED` is `false`);
- the pull request comes from a **fork** (a copy of the repository owned by someone else);
- the pull request is closed, or new commits have arrived since the failure, so the failure is out
  of date;
- the pull request has the `ci-fixer-skip` label;
- the pull request is a draft and you've asked it to skip drafts;
- it has already made a suggestion for this exact commit, or has reached its limit for the pull
  request (3 by default);
- the pull request is itself one of Copilot's fix suggestions (its branch starts with `ci-fix/`),
  so it never tries to fix its own fixes;
- the pull request doesn't target your main branch.

Every time it stays quiet, it writes the reason in the workflow run's log and summary page.

## The four modes

| Mode | How to choose it | What happens |
| --- | --- | --- |
| **Off** | Set `CI_FIXER_ENABLED` to `false` | Nothing runs at all |
| **Practice** | Set `CI_FIXER_DRY_RUN` to `true` | The suggestion request is written to the run's summary page only. No comment, no Copilot |
| **Ask a person** (default) | Don't add `COPILOT_AGENT_TOKEN` | A comment with a ready-to-copy request is posted. A person decides whether to send it to Copilot |
| **Automatic** | Add the `COPILOT_AGENT_TOKEN` secret | Copilot is asked straight away, and the comment links to its task |

If the automatic request fails for any reason, CI Fixer falls back to "ask a person".

## What keeps it safe

- **It only has the access it needs.** It can read code and logs and write comments. It cannot
  push code, approve, or merge.
- **It never runs pull-request code** while it holds secrets.
- **It treats all text from the pull request as untrusted.** Error lines are shown as plain text
  only, so they cannot add links, notify people, or sneak instructions to Copilot. Copilot is also
  told to ignore any instructions it finds inside logs.
- **It can't be tricked into staying quiet.** It only counts its own earlier comments, so someone
  pasting a fake one has no effect.
- **It has limits on everything**: how much log it reads, how long it waits, how many suggestions
  it makes.

The full list of risks and protections is in [security risks](security-risks.md).

## How the code is organized

| File | What it does |
| --- | --- |
| `.github/workflows/ci.yml` | Runs the checks on every pull request |
| `.github/workflows/ci-fixer.yml` | Starts CI Fixer after a failed check, with only the access it needs |
| `src/ci_fixer/runner.py` | The step-by-step flow: reads what happened, asks GitHub for details, decides, and posts |
| `src/ci_fixer/core.py` | The rules: when to stay quiet, which lines to keep, how to hide secrets, how to format the comment |
| `.github/skills/ci-failure-fix/SKILL.md` | The instructions Copilot follows to fix a failure |
| `AGENTS.md` | House rules for any AI assistant working in this repository |
| `tests/` | Automatic tests for all of the above. They never contact GitHub |

## Seeing what it did

Each run ends with one line in its log that records the result, for example
`"status": "skipped"` with the reason, or `"status": "prompt_posted"`. The run's summary page shows
the same information in readable form. See [settings](settings.md#the-result-line) for details.

## Current limits

- It works with GitHub Actions only, and expects the checks workflow to be named `CI`.
- It handles one pull request per failed run (the one in this repository).
- It does not help with pull requests from forks.
- Hiding secrets works by recognizing common patterns. It cannot catch every possible secret.
- Whether Copilot can be started automatically depends on your organization's GitHub plan and
  settings.
