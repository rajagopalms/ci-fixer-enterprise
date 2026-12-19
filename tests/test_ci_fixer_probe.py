"""Deliberately failing test used to exercise the CI fixer end to end. DO NOT MERGE.

The assertion message contains a synthetic, non-functional token-shaped value assembled at
runtime, so the run also checks that the fixer masks it in the rendered proposal.
"""


def test_ci_fixer_probe_fails_on_purpose():
    fake_token = "ghp_" + "x" * 30
    expected_total = 42
    actual_total = 41
    assert actual_total == expected_total, f"probe mismatch (fake credential {fake_token})"
