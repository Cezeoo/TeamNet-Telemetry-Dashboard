"""
ci_notify.py - Post a Jenkins build result to the Webex room (owner: Brian)

Called by the Jenkinsfile at the end of every build:
    python ci_notify.py SUCCESS
    python ci_notify.py FAILURE

Jenkins passes the build number, branch, commit and link as environment
variables (BUILD_NUMBER, GIT_BRANCH, GIT_COMMIT, BUILD_URL). The Webex token
and room come from Jenkins credentials (WEBEX_TOKEN, WEBEX_ROOM_ID).
"""

import os
import sys

from telemetry import config, webex


def build_message(status, env):
    icon = "✅" if status == "SUCCESS" else "❌"
    commit = env.get("GIT_COMMIT", "")[:7] or "?"
    return (f"{icon} **Jenkins build #{env.get('BUILD_NUMBER', '?')}: {status}**\n"
            f"Branch `{env.get('GIT_BRANCH', '?')}` · commit `{commit}`\n"
            f"[Open build]({env.get('BUILD_URL', '')})")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    status = argv[0].upper() if argv else "UNKNOWN"
    ok, info = webex.send_message(config.webex_settings(), build_message(status, os.environ))
    print("Webex build notice sent." if ok else f"Webex build notice skipped: {info}")
    return 0  # never fail the build because of a chat message


if __name__ == "__main__":
    sys.exit(main())
