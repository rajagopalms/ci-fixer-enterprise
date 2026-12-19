# Glossary

Plain-language explanations of the terms used in this repository, in alphabetical order.

- **Access token / token**: A long password-like string that lets a program act on GitHub on
  someone's behalf. Each token has a set of things it's allowed to do. Treat tokens like passwords.
- **Action (GitHub Action)**: A ready-made building block for a workflow, such as "download the
  code" or "install Python". Written by GitHub or by others, and reused with a `uses:` line.
- **AI assistant / coding agent**: An AI tool that can read code, run commands, and propose changes.
  Here, that's GitHub Copilot's coding agent. It can *suggest* changes as a pull request but cannot
  merge them.
- **Branch**: A separate line of work in a repository. Changes are made on a branch, then merged
  into the main branch through a pull request.
- **Branch protection / rulesets**: Repository rules that, for example, require checks to pass and a
  person to approve before anything is merged into the main branch.
- **CI (continuous integration)**: The automatic checks (tests, style checks) that run every time
  someone changes code. In this repository, the workflow named `CI` does this.
- **CODEOWNERS**: A file listing who must review changes to which files. GitHub asks those people to
  review automatically.
- **Commit / commit ID (SHA)**: A commit is a saved set of changes. Its ID, also called a *SHA*, is
  a long code such as `3d3c42e5…` that identifies exactly those changes and can never point to
  anything else.
- **Coverage (test coverage)**: How much of the code the automatic tests run through. This
  repository requires at least 90%.
- **Dependabot**: A GitHub service that checks for new versions of the tools a repository uses and
  opens pull requests to update them.
- **Dependency**: An outside package that a program needs in order to run.
- **Dry run / practice mode**: Doing everything except the final action. In practice mode CI Fixer
  writes what it *would* post to the run's summary page, but doesn't comment or contact Copilot.
- **Fork**: A copy of a repository owned by someone else. Pull requests from forks come from outside
  your repository, so CI Fixer ignores them.
- **GitHub Actions**: GitHub's system for running workflows automatically on GitHub's computers.
- **`GITHUB_TOKEN`**: A temporary token GitHub creates for each workflow run. It expires when the
  run ends, and each workflow says exactly what it may do.
- **JSON**: A simple text format for structured data, readable by both people and programs.
- **Job summary (run summary page)**: A page attached to each workflow run, where a workflow can
  write a readable report. Find it by opening the run in the **Actions** tab.
- **Label**: A tag added to a pull request, such as `ci-fixer-skip`.
- **Least privilege**: Giving a program only the access it needs and nothing more.
- **Lint / linter**: A tool that reads code and points out likely mistakes. This repository uses
  ruff.
- **Masking / redaction**: Replacing sensitive-looking text, such as passwords and keys, with `***`.
- **Merge**: Accepting a pull request's changes into the target branch. Only people merge in this
  setup.
- **Off switch (kill switch)**: A single setting that stops something immediately. For CI Fixer, set
  the variable `CI_FIXER_ENABLED` to `false`.
- **Pin / pinning**: Locking a tool to one exact version, for example by its commit ID, so it can't
  change without anyone noticing.
- **Prompt**: The written request given to an AI assistant.
- **Prompt injection**: Text, for example hidden in a log, that tries to trick an AI assistant into
  ignoring its instructions. CI Fixer marks log text as untrusted, and Copilot is told to ignore
  instructions found in it.
- **Pull request (PR)**: A proposal to merge changes from one branch into another, where people can
  discuss, check, and approve them.
- **Repository (repo)**: A project's files and their full history, stored on GitHub.
- **Runner**: The computer that runs a workflow. GitHub provides these, or organizations can run
  their own.
- **Secret (GitHub secret)**: A value, such as a token, stored securely in GitHub settings.
  Workflows can use it, but it's hidden from logs and can't be read back.
- **Skill (`SKILL.md`)**: A file of step-by-step instructions an AI assistant follows for a specific
  kind of task.
- **Supply-chain security**: Making sure the outside tools and packages you rely on can't be swapped
  for harmful ones.
- **Threat model**: A list of what could go wrong with a system and what prevents it. Ours is
  [security risks](security-risks.md).
- **Untrusted input**: Any text that someone outside your control could have written, such as branch
  names or log lines. It's handled as data, never followed as instructions.
- **Variable (GitHub variable)**: A named, non-secret setting stored in GitHub, used to configure
  workflows. CI Fixer's settings are variables.
- **Workflow**: A file in `.github/workflows/` that tells GitHub Actions what to do and when.
- **`workflow_run`**: A way to start one workflow when another one finishes. CI Fixer starts this
  way after the `CI` workflow fails. It's powerful (it can use secrets), so it must never run
  pull-request code.
- **zizmor**: A tool that checks workflow files for security problems. It runs on every pull
  request.
