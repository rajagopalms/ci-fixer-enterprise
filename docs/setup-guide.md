# Setup guide

This guide takes you from a fresh repository to CI Fixer running safely. Each step says *why* it
matters. Allow about 30 minutes, plus time for any approvals your organization needs.

## Before you start

- **Get approval.** Check that your organization allows GitHub Copilot's coding assistant and
  sharing CI logs with it. Your security or platform team can confirm.
- **Pick a low-risk repository** for your first try.
- **Read [security risks](security-risks.md)** so you know what CI Fixer does and doesn't protect
  against.
- **Decide on a license** with your legal team if others will reuse this code.

## Step 1: Add the files

Copy this repository's `.github/`, `src/`, `tests/`, `pyproject.toml`, and `requirements-dev.txt`
into your repository. The fixer expects your main branch to be your repository's default branch.

## Step 2: Protect your main branch

*Why: this is what guarantees a person reviews every change, including Copilot's.*

In **Settings → Rules → Rulesets** (or **Settings → Branches** on older setups), for your main
branch:

1. Require a pull request before merging, with at least one approval.
2. Require the `checks` status check to pass.
3. Don't allow anyone to bypass these rules, including bots.
4. Leave **Allow auto-merge** turned off (**Settings → General**).

## Step 3: Limit what workflows can do by default

*Why: each workflow in this repository asks for exactly the access it needs, so the default can be
the safest option.*

In **Settings → Actions → General → Workflow permissions**, choose **Read repository contents and
packages permissions**.

## Step 4: Name your reviewers

*Why: changes to CI Fixer itself should be checked by someone who understands the risks.*

Open `.github/CODEOWNERS`, replace the placeholder team names with real ones, and remove the `#`
at the start of each line. Then turn on **Require review from Code Owners** in your branch rules.

## Step 5: Keep outside tools up to date

*Why: CI Fixer uses a few outside tools, locked to exact versions. Dependabot suggests safe updates
each week.*

Make sure Dependabot is enabled in **Settings → Code security**. Choose someone to review its pull
requests. See [third-party code](third-party-code.md) for what to check.

## Step 6: Try it in practice mode

*Why: you can see exactly what CI Fixer would do, without it posting anything.*

1. Add the variable `CI_FIXER_DRY_RUN` with the value `true` (see [settings](settings.md) for how).
2. Open a test pull request that adds a test designed to fail.
3. Wait for the **CI** check to fail, then open the **CI fixer** run in the **Actions** tab.
4. Check its summary page: you should see the error lines and the request it would send, with any
   secret-looking text shown as `***`.
5. Check the pull request: there should be **no** comment from CI Fixer.
6. Close the test pull request without merging.

Also try: adding the `ci-fixer-skip` label, pushing a new commit while the old run is failing, and
setting `CI_FIXER_ENABLED` to `false`. In each case, CI Fixer should stay quiet and say why.

## Step 7: Turn it on

Set `CI_FIXER_DRY_RUN` to `false`. CI Fixer now comments on failing pull requests with a
ready-to-copy request. A person decides whether to send it to Copilot.

## Step 8 (optional): Let Copilot start automatically

Only do this once your organization has approved it.

1. Get the credential your GitHub administrator recommends, with only the access the Copilot
   tasks feature needs.
2. Add it as a secret named `COPILOT_AGENT_TOKEN`. For tighter control, use an organization secret
   limited to chosen repositories, or an environment secret with approval rules.
3. Watch the first few runs and the suggestions Copilot makes.

## Keep an eye on it

Each run records its result in a single log line (see [settings](settings.md#the-result-line)).
Watch how often it runs, why it skips, how often suggestions are useful, and whether anything
secret-looking slipped through.

## Rolling out more widely

Expand to more repositories only after your security, platform, and repository owners are happy
with the trial. Review again whenever workflows, access, or Copilot's abilities change.

## Turning it off

- **Stop everything:** set the variable `CI_FIXER_ENABLED` to `false`. This takes effect on the
  next failed check, with no code change.
- **Stop automatic Copilot requests only:** delete the `COPILOT_AGENT_TOKEN` secret. CI Fixer goes
  back to posting ready-to-copy requests.
