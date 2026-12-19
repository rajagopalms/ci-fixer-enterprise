# Supply-chain controls

This page records how third-party code enters the repository and how it is kept current. Update
it in the same pull request as any change to action pins or development dependencies.

## Workflow action pins

Every action is pinned to a full commit SHA with the release tag as a comment. A tag can be moved
by whoever controls the action repository; a commit SHA cannot.

| Action | Pinned commit | Release | Verified |
| --- | --- | --- | --- |
| `actions/checkout` | `11d5960a326750d5838078e36cf38b85af677262` | v4.4.0 | 2026-12-19 |
| `actions/setup-python` | `a26af69be951a213d495a4c3e4e4022e16d87065` | v5.6.0 | 2026-12-19 |

**How these were verified:** `git ls-remote --tags https://github.com/<owner>/<action>.git` was run
against the upstream repositories. Both `v4` (checkout) and `v5` (setup-python), the floating
tags previously used, resolved to the commits above, so pinning froze the versions already in use
rather than upgrading them.

**To update a pin:**

1. Prefer the Dependabot pull request, which updates the SHA and the version comment together.
2. Confirm the new SHA is reachable from the upstream release tag (`git ls-remote`) and read the
   release notes for permission or behavior changes.
3. Update the table above and get code-owner review.

## Privileged-job isolation

The `CI fixer` job holds a pull-request write token and, optionally, the Copilot credential. It
installs **nothing** from a package index: it runs the fixer from the checked-out default-branch
source with `PYTHONPATH=src` and the standard library only. Keep `dependencies = []` in
`pyproject.toml`. Adding a runtime dependency would put a package index in the trust path of the
credential-holding job and needs security review.

All checkouts use `persist-credentials: false` so no token is written to `.git/config`.

## Development dependencies

`requirements-dev.txt` pins exact versions of the CI tools (pytest, pytest-cov, ruff, zizmor). They
run only in the unprivileged `CI` job, which has `contents: read`.

For stricter environments, consider compiling a hash-locked file (`pip-compile --generate-hashes`
or `uv pip compile --generate-hashes`) and installing with `--require-hashes`. This is not done by
default because hashes are platform-specific and need a regeneration process.

## Automated maintenance

`.github/dependabot.yml` proposes weekly, grouped updates for actions and pip tools, with a
seven-day cooldown on new releases. Dependabot pull requests run the same required checks and
review as any other change. Nothing is merged automatically.

## Workflow security linting

CI runs [zizmor](https://docs.zizmor.sh/) in offline mode over `.github/`. The one accepted
finding, `dangerous-triggers` for the `workflow_run` trigger, is suppressed inline in
`ci-fixer.yml` with its justification: the job runs default-branch code only and never checks out
the pull request. Any new suppression needs the same inline justification and security review.
