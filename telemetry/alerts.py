"""
alerts.py - Compare a Snapshot against the thresholds (owner: Andrei)

Rules:
  1. CPU        5-minute average CPU >= cpu_five_min_pct           -> CRITICAL
  2. Memory     a watched memory pool's used % >= memory_used_pct  -> CRITICAL
                (only pools listed in memory_pools, default "Processor": on IOS XE
                 the small lsmpi_io pool is always ~100% full by design)
  3. Link down  interface is admin UP but operationally DOWN       -> WARNING
  4. Errors     in-errors + out-errors >= interface_errors         -> WARNING

Interfaces that an engineer shut down on purpose (admin DOWN) are ignored.
Each alert has a `key` so the app can tell whether the set of problems has
changed since the last check, and only message Webex when it has.
"""

from dataclasses import dataclass

CRITICAL = "CRITICAL"
WARNING = "WARNING"


@dataclass(frozen=True)
class Alert:
    severity: str
    key: str          # stable ID, e.g. "cpu" or "link:GigabitEthernet2"
    message: str


def check(snapshot, thresholds):
    """Return a list of Alerts (empty list = healthy)."""
    alerts = []

    cpu_limit = thresholds["cpu_five_min_pct"]
    cpu = snapshot.cpu["five_minutes"]
    if cpu >= cpu_limit:
        alerts.append(Alert(CRITICAL, "cpu", f"CPU 5-min average is {cpu}% (limit {cpu_limit}%)"))

    mem_limit = thresholds["memory_used_pct"]
    watched = thresholds.get("memory_pools", ["Processor"])
    for pool in snapshot.memory:
        if pool["name"] in watched and pool["used_pct"] >= mem_limit:
            alerts.append(Alert(CRITICAL, f"memory:{pool['name']}",
                                f"{pool['name']} memory is {pool['used_pct']}% used (limit {mem_limit}%)"))

    err_limit = thresholds["interface_errors"]
    for intf in snapshot.interfaces:
        if intf["admin_up"] and not intf["oper_up"]:
            alerts.append(Alert(WARNING, f"link:{intf['name']}",
                                f"{intf['name']} is enabled but DOWN ({intf['oper_status']})"))
        errors = intf["in_errors"] + intf["out_errors"]
        if errors >= err_limit:
            alerts.append(Alert(WARNING, f"errors:{intf['name']}",
                                f"{intf['name']} has {errors} errors (limit {err_limit})"))
    return alerts


def alert_keys(alerts):
    return frozenset(a.key for a in alerts)
