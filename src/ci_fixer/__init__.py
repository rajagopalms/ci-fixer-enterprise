"""CI Fixer: suggests fixes for failed CI checks using an AI assistant, with a person reviewing.

The code is split into two files:

- ``core.py``: the rules (what to keep, when to stay quiet, how to word things). No network.
- ``runner.py``: the step-by-step flow that talks to GitHub. Start reading at ``run()``.
"""

# The package version. pyproject.toml reads it from here, and each run prints it in its result
# line, so you can tell which version produced a given comment.
__version__ = "0.2.0"
