# Troubleshooting

Start with the **CI fixer** run in your repository's **Actions** tab. Its summary page and the
last line of its log (the [result line](settings.md#the-result-line)) say what happened and why.

## I need to stop CI Fixer right now

Set the variable `CI_FIXER_ENABLED` to `false` (**Settings → Secrets and variables → Actions →
Variables**). CI Fixer stops on the next failed check.

To keep the comments but stop automatic Copilot requests, delete the `COPILOT_AGENT_TOKEN` secret
instead.

## A check failed but CI Fixer did nothing

1. **Did the CI fixer run start?** If it shows as "skipped" in the Actions tab, check that
   `CI_FIXER_ENABLED` isn't `false` and that the pull request isn't from a fork.
2. **Read the reason.** If the run finished, its result line has a `detail` explaining why. Common
   reasons:

   | Reason shown | What it means | What to do |
   | --- | --- | --- |
   | "head moved to…" / "stale commit" | New commits arrived after the failure | Nothing: the newest run is checked instead |
   | "is closed" | The pull request was closed | Nothing |
   | "has the ci-fixer-skip label" | Someone asked CI Fixer to leave this one alone | Remove the label if you want suggestions |
   | "is a draft" | Drafts are skipped (`CI_FIXER_SKIP_DRAFTS`) | Mark it ready for review, or change the setting |
   | "already has a fix proposal" | CI Fixer already commented for this commit | Look for the earlier comment |
   | "limit 3" | The pull request reached its suggestion limit | Raise `CI_FIXER_MAX_PROPOSALS` if needed |
   | "agent fix branch" | This is one of Copilot's own fix suggestions | Nothing: this prevents loops |
   | "PR targets …" | The pull request doesn't target your main branch | Nothing |

3. **Is the status `dry_run`?** Practice mode is on. The suggestion is on the summary page by
   design. Set `CI_FIXER_DRY_RUN` to `false` to post comments.

## The CI fixer run failed (red)

The run shows a red error message explaining the cause, with any secret-looking text hidden.
Common causes:

- A setting has an invalid value, for example `CI_FIXER_MAX_PROPOSALS` set to `lots`. Fix the
  value in your variables.
- GitHub was having problems, or a command took longer than 60 seconds.

After fixing the cause, select **Re-run failed jobs** on the CI fixer run.

## Copilot didn't start automatically

1. Check that the `COPILOT_AGENT_TOKEN` secret exists and is available to this repository.
2. Look for the error in the log. It includes a status code and a GitHub request ID:
   - **401 or 403**: the credential is wrong, expired, or doesn't have the right access, or
     Copilot isn't enabled for the repository.
   - **429 or 503**: GitHub was busy. CI Fixer already tried up to three times.
   - Give the request ID to GitHub Support if you need their help.
3. CI Fixer will still have posted a ready-to-copy request, so nobody is blocked.

Never paste credentials into issues, comments, or logs while troubleshooting.

## The error says "task started but the PR comment failed"

Copilot was asked for a fix, but the comment recording it couldn't be posted. Because CI Fixer
looks for that comment to avoid repeating itself, re-running could ask Copilot a second time.
Find the task by the ID shown in the error and close it (and any pull request it opened) before
re-running.

## Something secret appeared in a comment or summary

1. Set `CI_FIXER_ENABLED` to `false` to prevent more.
2. Treat it as a possible leak: note the run and comment links.
3. Follow your organization's incident process, and replace (rotate) the exposed credential.
4. Remove or hide the content using your normal process.
5. Add the leaked pattern to the tests in `tests/test_core.py` and to the patterns in
   `src/ci_fixer/core.py`, then have it reviewed before turning CI Fixer back on.

## Copilot's suggestion is wrong or unsafe

Don't merge it. Close it or ask for changes. To stop suggestions on one pull request, add the
`ci-fixer-skip` label. Tell the CI Fixer owner about repeated problems. Never turn off branch
protection to get a suggestion through.
