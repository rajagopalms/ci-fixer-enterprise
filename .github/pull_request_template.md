<!--
  This template appears automatically when you open a pull request.
  Fill in each section; delete any hint text in angle brackets.
-->

## What changed and why
<!-- A short description. Link the failing run or issue if there is one. -->

## How I checked it
<!-- Tick what you ran. If you couldn't run something, say so and why. -->

- [ ] `python -m ruff check .`: looks for likely mistakes
- [ ] `python -m ruff format --check .`: checks code layout
- [ ] `python -m pytest -v`: runs the tests, including the 90% coverage minimum
- [ ] `zizmor --offline .github`: security check (needed if you changed workflows or Dependabot settings)

## Safety checklist
- [ ] I didn't weaken, skip, or delete a test to make a check pass.
- [ ] Workflow and token access is unchanged, or I've explained below why the change is needed.
- [ ] No passwords, keys, customer data, or sensitive logs in code, test data, prompts, or tests.
- [ ] If I changed a GitHub Action's version, I checked it and updated `docs/third-party-code.md`.
- [ ] If I changed how secrets are hidden in logs, the related tests are kept or extended.

## Risk
<!-- How risky is this change, and what should reviewers look at most closely? -->
