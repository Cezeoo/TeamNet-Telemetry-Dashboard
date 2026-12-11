"""
config.py - Settings for the app

Secrets (router password, Webex token) are NEVER written in the code.
They are read from environment variables, or from a file called .env
in the project folder (copy .env.example to .env and fill it in).
.env is listed in .gitignore, so it is never pushed to GitHub.

Thresholds (when to raise an alert) live in thresholds.json so they can be
changed without touching the code.
"""

import json
import os
from dataclasses import dataclass

DEFAULT_THRESHOLDS = {
    "cpu_five_min_pct": 80,     # alert if 5-minute CPU average is at or above this
    "memory_used_pct": 85,      # alert if a memory pool is at least this full
    "interface_errors": 100,    # alert if in-errors + out-errors reach this
    "memory_pools": ["Processor"],  # pools to watch (lsmpi_io is always ~100% on IOS XE)
}


def load_dotenv(path=".env"):
    """
    Read KEY=VALUE lines from a .env file into os.environ.
    Lines starting with # are comments. Existing environment variables win,
    so a value set in Jenkins or the terminal is not overwritten.
    """
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class DeviceSettings:
    host: str
    port: int
    username: str
    password: str


@dataclass
class WebexSettings:
    token: str
    room_id: str

    @property
    def configured(self):
        return bool(self.token and self.room_id)


def device_settings():
    """Router connection details from the environment."""
    return DeviceSettings(
        host=os.environ.get("NETCONF_HOST", "devnetsandboxiosxec8k.cisco.com"),
        port=int(os.environ.get("NETCONF_PORT", "830")),
        username=os.environ.get("NETCONF_USERNAME", ""),
        password=os.environ.get("NETCONF_PASSWORD", ""),
    )


def webex_settings():
    """Webex bot token and room ID from the environment."""
    return WebexSettings(
        token=os.environ.get("WEBEX_TOKEN", ""),
        room_id=os.environ.get("WEBEX_ROOM_ID", ""),
    )


def load_thresholds(path="thresholds.json"):
    """Thresholds from thresholds.json, falling back to the defaults above."""
    thresholds = dict(DEFAULT_THRESHOLDS)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            thresholds.update(json.load(f))
    return thresholds
