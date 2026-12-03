"""Deliberate failure used only to capture screenshot 05 (failing Actions).

Lives under jobs/tests because pyproject.toml sets
testpaths = ["services", "eval", "jobs"], so this is the path CI actually
collects. Push it, capture the red run as
screenshots/ashar/05-actions-failing.png, then revert it with a follow-up
commit. It must never stay on main.
"""


def test_deliberate_failure_for_screenshot_05() -> None:
    assert False, "deliberate failure for screenshot 05"
