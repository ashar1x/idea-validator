"""Deliberate failure used only to capture screenshot 05 (failing Actions).

This file exists for one CI run: push it, capture the red run as
screenshots/ashar/05-actions-failing.png, then revert it with a follow-up
commit. It must never stay on main.
"""


def test_deliberate_failure_for_screenshot_05() -> None:
    assert False, "deliberate failure for screenshot 05"
