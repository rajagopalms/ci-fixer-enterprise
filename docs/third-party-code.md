# Third-party code

CI Fixer relies on a few tools written by other people. This page explains how we make sure those
tools can't be swapped for something harmful, and how to update them safely. (Security teams call
this *supply-chain security*.)

Update this page in the same pull request whenever you change a tool's version.

## GitHub Actions: locked to exact versions

Our workflows use two ready-made GitHub Actions: one that downloads the repository's code
(`actions/checkout`) and one that installs Python (`actions/setup-python`).

A version name like `v7` is just a label, and whoever controls the Action can move that label to
different code. So instead we refer to each Action by its **commit ID** (also called a *SHA*), a
long code that always points to exactly the same contents. The version name is kept in a comment
next to it so people can still read it:

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
```

| Action | Commit ID | Version | Last checked |
| --- | --- | --- | --- |
| `actions/checkout` | `3d3c42e5aac5ba805825da76410c181273ba90b1` | v7.0.1 | 2026-12-19 |
| `actions/setup-python` | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` | v7.1.0 | 2026-12-19 |

**How these were checked:** we asked GitHub directly which commit each version label points to (`git
ls-remote --tags https://github.com/<owner>/<action>.git`). Each commit ID above is the one both the
exact version and the `v7` label point to. Both commits carry verified signatures, are part of the
Action's main history, and were released well before our 7-day waiting period.

**What changed in the move to v7:** checkout went from v4.4.0 to v7.0.1 and setup-python from
v5.6.0 to v7.1.0. Both now need a recent GitHub runner (v2.327.1 or later). GitHub's own runners
already qualify; if you run your own, update them. Checkout v6 changed where it stores credentials,
which doesn't affect us because we don't keep them. Checkout v7 refuses to download code from fork
pull requests in workflows like ours unless told otherwise. We never download pull-request code, so
this doesn't affect us, and it's a welcome extra safety net. Setup-python v7 removed an option
(`pip-install`) that we don't use.

### How to update an Action

1. Wait for Dependabot's pull request. It updates the commit ID and the version comment together.
2. Check that the new commit ID matches the version label (`git ls-remote`, as above), and read
   the release notes for changes to permissions or behavior.
3. Update the table above and ask a code owner to review.

## The part that holds secrets installs nothing

The **CI fixer** workflow has permission to comment on pull requests and may hold the Copilot
credential. To keep that part as small and safe as possible, it doesn't download any packages. It
runs CI Fixer directly from your repository's code, using only tools built into Python.

That's why `pyproject.toml` says `dependencies = []`. Adding a dependency would mean trusting a
package download in the most sensitive part of the system, so it needs a security review.

Every workflow also tells `actions/checkout` not to leave GitHub's access key on disk
(`persist-credentials: false`).

## Checking tools

`requirements-dev.txt` lists the exact versions of the tools used to check the code: pytest (runs
tests), pytest-cov (measures how much code the tests cover), ruff (finds mistakes and keeps the
layout tidy), and zizmor (checks workflows for security problems). They only run in the **CI**
workflow, which can read code but can't change anything.

For extra protection, some organizations also lock each tool's file fingerprint (a *hash*) so a
changed download is rejected. Tools such as `pip-compile --generate-hashes` or
`uv pip compile --generate-hashes` can create that file. We don't do this by default because
fingerprints differ between operating systems and need a process to keep them current.

## Automatic update suggestions

`.github/dependabot.yml` asks Dependabot to check for new versions of the Actions and checking
tools every week. It waits 7 days after a release before suggesting it, which gives the community
time to spot a bad release. Its pull requests go through the same checks and reviews as any other
change. Nothing is merged automatically.

## Workflow security checks

On every pull request, CI runs [zizmor](https://docs.zizmor.sh/), a tool that looks for risky
patterns in workflow files. It flags one thing we accept on purpose: the CI fixer workflow is
started by another workflow finishing (`workflow_run`), which is risky if misused. We've marked
that line in `ci-fixer.yml` with an explanation: the workflow only ever runs your main branch's
code and never downloads the pull request. Any new exception needs the same kind of explanation
and a security review.
