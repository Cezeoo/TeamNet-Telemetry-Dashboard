"""
netconf_client.py - Get telemetry from the router over NETCONF (owner: Gavin)

NETCONF (RFC 6241) runs over SSH on port 830. We send <get> requests with a
"subtree filter": a small piece of XML that says which part of the device's
YANG data we want. The router answers with XML that follows the same YANG model.

YANG models used (all built into Cisco IOS XE):
  Cisco-IOS-XE-interfaces-oper   interface status, speed, errors, traffic
  Cisco-IOS-XE-process-cpu-oper  CPU utilisation (5 s, 1 min, 5 min)
  Cisco-IOS-XE-memory-oper       memory pools: total / used / free
  Cisco-IOS-XE-native            running config (we only read the hostname)

This module only fetches raw XML. parser.py turns it into Python data,
so the parsing can be unit-tested without a router.
"""

import os

INTERFACES_FILTER = """
<interfaces xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-interfaces-oper">
  <interface/>
</interfaces>
"""

CPU_FILTER = """
<cpu-usage xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-process-cpu-oper">
  <cpu-utilization>
    <five-seconds/>
    <one-minute/>
    <five-minutes/>
  </cpu-utilization>
</cpu-usage>
"""

MEMORY_FILTER = """
<memory-statistics xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-memory-oper"/>
"""

HOSTNAME_FILTER = """
<native xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-native">
  <hostname/>
</native>
"""

SAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "samples")


class NetconfError(Exception):
    """Raised when the router cannot be reached or refuses a request."""


def fetch_raw(settings, timeout=30):
    """
    Open ONE NETCONF session and return the four XML replies as strings:
    {"hostname": ..., "interfaces": ..., "cpu": ..., "memory": ...}

    `settings` is a config.DeviceSettings.
    """
    if not settings.username or not settings.password:
        raise NetconfError("NETCONF_USERNAME / NETCONF_PASSWORD are not set (see .env.example).")

    # Imported here so the rest of the app (and the tests) work without ncclient.
    from ncclient import manager
    from ncclient.transport.errors import AuthenticationError, SSHError

    try:
        with manager.connect(
            host=settings.host,
            port=settings.port,
            username=settings.username,
            password=settings.password,
            hostkey_verify=False,          # lab sandbox: host key changes between rebuilds
            device_params={"name": "iosxe"},
            allow_agent=False,
            look_for_keys=False,
            timeout=timeout,
        ) as m:
            return {
                "hostname": m.get_config(source="running", filter=("subtree", HOSTNAME_FILTER)).xml,
                "interfaces": m.get(filter=("subtree", INTERFACES_FILTER)).xml,
                "cpu": m.get(filter=("subtree", CPU_FILTER)).xml,
                "memory": m.get(filter=("subtree", MEMORY_FILTER)).xml,
            }
    except AuthenticationError as e:
        raise NetconfError(f"Login refused by {settings.host}. Check the username and password. ({e})")
    except SSHError as e:
        raise NetconfError(f"Could not open SSH/NETCONF to {settings.host}:{settings.port}. ({e})")
    except OSError as e:
        raise NetconfError(f"Network error reaching {settings.host}:{settings.port}. ({e})")


def load_samples(folder=SAMPLES_DIR):
    """
    Demo mode: read saved router replies from samples/ instead of a live router.
    Used by the unit tests and when the sandbox is down. The dashboard says
    'DEMO DATA' when this is used, so it is never mistaken for live data.
    """
    raw = {}
    for key in ("hostname", "interfaces", "cpu", "memory"):
        with open(os.path.join(folder, f"{key}.xml"), encoding="utf-8") as f:
            raw[key] = f.read()
    return raw
