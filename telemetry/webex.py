"""
webex.py - Send alerts to a Webex Teams room (owner: Andrei)

Webex has a REST API over HTTPS. To post a message we send:

    POST https://webexapis.com/v1/messages
    Authorization: Bearer <bot token>
    {"roomId": "<room id>", "markdown": "<text>"}

A reply of HTTP 200 means the message was posted. The token belongs to a
Webex bot (created at developer.webex.com) that has been added to the room.
"""

import requests

MESSAGES_URL = "https://webexapis.com/v1/messages"
TIMEOUT = 10


def send_message(settings, markdown):
    """
    Post a markdown message. `settings` is a config.WebexSettings.
    Returns (True, message_id) on success, (False, reason) on failure.
    Never raises, so a Webex problem can't crash the dashboard.
    """
    if not settings.configured:
        return False, "WEBEX_TOKEN / WEBEX_ROOM_ID not set"
    try:
        r = requests.post(
            MESSAGES_URL,
            headers={"Authorization": f"Bearer {settings.token}"},
            json={"roomId": settings.room_id, "markdown": markdown},
            timeout=TIMEOUT,
        )
    except requests.RequestException as e:
        return False, f"could not reach Webex ({e.__class__.__name__})"
    if r.status_code == 200:
        return True, r.json().get("id", "")
    if r.status_code == 401:
        return False, "Webex refused the token (401). Check WEBEX_TOKEN."
    if r.status_code == 404:
        return False, "Room not found (404). Check WEBEX_ROOM_ID and that the bot is in the room."
    return False, f"Webex returned HTTP {r.status_code}"


def format_alerts(snapshot, alerts):
    """Markdown message for a new set of alerts."""
    icon = {"CRITICAL": "🔴", "WARNING": "🟠"}
    lines = [
        f"**⚠️ Device health alert: {snapshot.hostname}**",
        f"_{snapshot.collected_at} · {len(alerts)} issue(s) · source: {snapshot.source}_",
        "",
    ]
    lines += [f"- {icon.get(a.severity, '•')} **{a.severity}** {a.message}" for a in alerts]
    return "\n".join(lines)


def format_all_clear(snapshot):
    """Markdown message when every earlier alert has cleared."""
    return (f"**✅ All clear: {snapshot.hostname}**\n"
            f"_{snapshot.collected_at}_ · CPU {snapshot.cpu['five_minutes']}% (5 min), "
            f"all enabled interfaces up.")
