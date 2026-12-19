## Summary
<!-- What changed and why. Link the failing run or issue if relevant. -->

## Verification
<!-- Commands run and their results. State any check that could not be run. -->

- [ ] `python -m ruff check .`
- [ ] `python -m ruff format --check .`
- [ ] `python -m pytest -v` (includes the coverage gate)
- [ ] `zizmor --offline .github` (if workflows or Dependabot config changed)

## Safety review
- [ ] No test was weakened, skipped, or deleted to make a check pass.
- [ ] Workflow and token permissions are unchanged, or the change and its need are documented.
- [ ] No credentials, customer data, or sensitive logs in code, fixtures, prompts, or tests.
- [ ] Action pin changes are verified and recorded in `docs/supply-chain.md`.
- [ ] Redaction/filtering changes keep or extend the redaction tests.

## Risk
<!-- Risk level and where reviewers should focus. -->
