# Changelog

All notable changes to CI Fixer. Newest first.

## Unreleased: plain-language documentation

### Easier to read
- Every document was rewritten in plain language, task-first, with a new
  [glossary](docs/glossary.md) for the terms that can't be avoided.
- The large architecture diagram was replaced by a simple five-step picture.
- The README now starts with a one-sentence summary, a quick start, and an "I want to…" guide.
- Code, workflows, and settings files now explain what each part does and why, for newcomers.
  `runner.py`'s `run()` is broken into numbered steps that match the documentation.
- The practice-mode (dry-run) summary message is clearer. No other behavior changed.

### Renamed documents
| Old name | New name |
| --- | --- |
| `docs/agentic-ai-architecture.md` | `docs/how-it-works.md` |
| `docs/configuration.md` | `docs/settings.md` |
| `docs/deployment.md` | `docs/setup-guide.md` |
| `docs/operations-runbook.md` | `docs/troubleshooting.md` |
| `docs/threat-model.md` | `docs/security-risks.md` |
| `docs/supply-chain.md` | `docs/third-party-code.md` |

Entries below this point use the old names.

## 0.2.0: enterprise hardening

### Security
- Only marker comments authored by the fixer identity count toward repeat and cap checks; forged
  markers can no longer suppress proposals. SHA matching is exact.
- Untrusted branch names, step names, and log lines are rendered as code spans or fences sized to
  defeat backtick break-out, preventing Markdown/HTML injection and `@mention` spam.
- Copilot task links are embedded only if they are HTTPS URLs on the GitHub host.
- Redaction now also covers AWS STS, Google, Slack, npm, JWT, basic-auth, PEM private-key headers,
  URL-embedded credentials, and secret-like `key=value` assignments. Step names are masked too.
- Failed logs are streamed and capped at 5 MiB; `gh` calls time out after 60 seconds.
- The fixer job runs from source and installs nothing from a package index.
- Workflows deny all permissions by default, grant per job, and never persist git credentials.
- Third-party actions are pinned to verified commit SHAs (see `docs/supply-chain.md`).
- The agent credential is only sent over HTTPS; error output is masked.

### Reliability
- The PR is re-read from the API: closed PRs, stale commits, and PRs whose head or base is in
  another repository are skipped. The linked PR is matched by base repository, not position.
- Copilot API retries are limited to HTTP 429/503 and connection failures (honoring
  `Retry-After`), so retries cannot create duplicate tasks.
- If a task starts but the PR comment fails, the job fails with the task ID for cleanup.
- The `ci-fixer` console script now has the same error handling as `python -m ci_fixer`.
- Failed-job listing is paginated.

### Operations
- Kill switch (`CI_FIXER_ENABLED`), dry-run mode, configurable proposal cap, opt-out label, and
  draft skipping, all via GitHub variables.
- `GITHUB_API_URL`/`GITHUB_SERVER_URL` are honored for GitHub Enterprise Cloud data residency.
- One structured `ci_fixer_outcome` JSON line per run, plus job-summary entries and `::error`
  annotations.

### Quality and governance
- Tests for the runner and API client (81 tests in total); 90% branch-coverage gate.
- Ruff security (`S`) and additional lint rule sets; zizmor workflow audit and package-install
  check in CI.
- Dependabot with a seven-day cooldown, CODEOWNERS template, and PR template with a safety
  checklist.
- New docs: configuration reference and supply-chain controls; threat model, deployment,
  runbook, and architecture updated.

## 0.1.0
- Initial scaffold.
