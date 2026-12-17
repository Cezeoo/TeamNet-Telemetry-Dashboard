"""Tests for ci_notify.py - the Jenkins -> Webex build message."""

from unittest.mock import patch

import ci_notify


def test_success_message():
    """TC-25: success message has the build number, short commit and a link."""
    msg = ci_notify.build_message("SUCCESS", {"BUILD_NUMBER": "7", "GIT_BRANCH": "origin/main",
                                              "GIT_COMMIT": "abc1234def", "BUILD_URL": "http://j/7/"})
    assert "✅" in msg and "#7" in msg and "abc1234" in msg and "abc1234d" not in msg and "http://j/7/" in msg


def test_failure_message_and_never_fails_build():
    """TC-26: failure message uses ❌, and the script exits 0 even if Webex is not configured."""
    assert "❌" in ci_notify.build_message("FAILURE", {})
    with patch("ci_notify.webex.send_message", return_value=(False, "not set")):
        assert ci_notify.main(["FAILURE"]) == 0
