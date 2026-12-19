# CI Fixer

**When the automatic checks on a pull request fail, CI Fixer gathers the error message and asks an
AI coding assistant (GitHub Copilot) to suggest a fix. A person always reviews the suggestion.
Nothing is ever merged automatically.**

New to some of these words? The [glossary](docs/glossary.md) explains every term in plain
language.

## How it works

```mermaid
flowchart LR
    A[Checks fail on a pull request] --> B[CI Fixer reads the error]
    B --> C[Passwords and keys are hidden]
    C --> D[AI assistant suggests a fix]
    D --> E[A person reviews and decides]
```

1. Someone opens a pull request, and the automatic checks (tests, style checks) fail.
2. CI Fixer wakes up, reads the failure, and picks out the few lines that explain the error.
3. Anything that looks like a password or access key is replaced with `***`.
4. CI Fixer either asks Copilot to suggest a fix, or posts a ready-to-copy request on the pull
   request so a person can decide whether to send it.
5. Copilot's suggestion arrives as a **separate** pull request. It goes through the same checks and
   human review as any other change.

For the full walkthrough, read [how it works](docs/how-it-works.md).

## Is it safe?

Short answer: it was built to be careful, but it is a starting point that your security team
should review before real use.

- **It never merges anything.** People stay in control of every change.
- **It never runs code from the pull request** while it has access to secrets.
- **It only has the access it needs**: read the code and logs, write a comment.
- **It hides secret-looking text** before sharing logs. This catches common patterns, not
  everything, so keep real secrets out of logs anyway.
- **It has an off switch.** One setting stops it immediately.

Details are in [security risks and protections](docs/security-risks.md).

## Quick start

1. Copy this repository's files into your repository (or use it as a template).
2. In your repository's **Settings → Rules** (or branch protection), require the `checks` job to
   pass and require a review before merging. Keep auto-merge off.
3. Turn on practice mode: in **Settings → Secrets and variables → Actions → Variables**, add
   `CI_FIXER_DRY_RUN` with the value `true`. In practice mode, CI Fixer only writes its suggestion
   to the workflow run's summary page. It does not comment or contact Copilot.
4. Open a test pull request with a failing test, and look at the **CI fixer** run's summary.
5. When you are happy, set `CI_FIXER_DRY_RUN` to `false`. CI Fixer will now comment on failing pull
   requests with a ready-to-copy request for Copilot.
6. Optional: to have Copilot start automatically, add a secret named `COPILOT_AGENT_TOKEN`. Ask
   your GitHub administrator which credential to use.

The [setup guide](docs/setup-guide.md) walks through each step, and [settings](docs/settings.md)
lists every option. **To turn CI Fixer off**, add the variable `CI_FIXER_ENABLED` with the value
`false`.

## Find what you need

| I want to… | Read |
| --- | --- |
| Understand what CI Fixer does | [How it works](docs/how-it-works.md) |
| Set it up in my repository | [Setup guide](docs/setup-guide.md) |
| Change how it behaves | [Settings](docs/settings.md) |
| Fix a problem | [Troubleshooting](docs/troubleshooting.md) |
| Know what could go wrong and what prevents it | [Security risks and protections](docs/security-risks.md) |
| Understand how outside tools are kept up to date safely | [Third-party code](docs/third-party-code.md) |
| Look up a term | [Glossary](docs/glossary.md) |
| Change the code | [Code tour](#code-tour) below, then [AGENTS.md](AGENTS.md) for the house rules |

## Code tour

| File | What it is for |
| --- | --- |
| `.github/workflows/ci.yml` | The automatic checks that run on every pull request |
| `.github/workflows/ci-fixer.yml` | Starts CI Fixer when those checks fail |
| `.github/workflows/copilot-setup-steps.yml` | Prepares Copilot's workspace (the file name is required by Copilot) |
| `src/ci_fixer/runner.py` | The step-by-step flow: talks to GitHub, decides, and posts the result |
| `src/ci_fixer/core.py` | The rules and text handling: when to skip, which lines to keep, how to hide secrets |
| `tests/` | Automatic tests that check the rules without contacting GitHub |
| `AGENTS.md` | House rules for AI assistants working in this repository (the file name is a convention AI tools look for) |
| `.github/skills/ci-failure-fix/SKILL.md` | Step-by-step instructions Copilot follows when fixing a failure |
| `.github/dependabot.yml` | Asks Dependabot to suggest updates to outside tools every week |
| `.github/CODEOWNERS` | Template for naming who must review changes to sensitive files |

Both Python files start with a plain-language overview, and `runner.py`'s `run()` function is
broken into numbered steps.

## Run the checks on your computer

These are the same checks that run on every pull request. Run them from the repository folder:

```powershell
python -m pip install -r requirements-dev.txt   # install the checking tools
python -m ruff check .                          # look for common mistakes
python -m ruff format --check .                 # check the code layout is consistent
python -m pytest -v                             # run the tests (needs 90% of the code tested)
zizmor --offline .github                        # check the workflow files for security issues
python -m pip install --no-deps .               # check the package installs cleanly
```

## Project status and license

This is a well-tested starting point, not a certified product. Have your security and platform
teams review it before real use. The repository has no license file yet: decide on one with the
repository owner and your legal team before others reuse it.
