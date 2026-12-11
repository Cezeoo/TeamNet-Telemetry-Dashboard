"""
parser.py - Turn the router's XML replies into Python data (owner: Gavin)

The router answers NETCONF requests in XML. Every element has a namespace,
e.g. {http://cisco.com/ns/yang/Cisco-IOS-XE-interfaces-oper}name. We use the
"{*}" wildcard so we can find elements by their short name without typing
the full namespace each time.

Every function here takes an XML string and returns plain Python data
(dicts and lists). No network, no printing - easy to unit test.
"""

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime


def _root(xml_text):
    try:
        return ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ValueError(f"Reply is not valid XML: {e}")


def _text(elem, tag, default=""):
    """Text of the first child called `tag` (any namespace), or default."""
    child = elem.find(f"{{*}}{tag}")
    return child.text.strip() if child is not None and child.text else default


def _int(elem, tag, default=0):
    try:
        return int(_text(elem, tag, str(default)))
    except ValueError:
        return default


# ---------------------------------------------------------------------------
# Hostname
# ---------------------------------------------------------------------------
def parse_hostname(xml_text):
    root = _root(xml_text)
    node = next(root.iterfind(".//{*}hostname"), None)
    return node.text.strip() if node is not None and node.text else "unknown"


# ---------------------------------------------------------------------------
# Interfaces (Cisco-IOS-XE-interfaces-oper)
# ---------------------------------------------------------------------------
def _is_up(status):
    """IOS XE reports 'if-state-up' / 'if-oper-state-ready'; standard models say 'up'."""
    status = status.lower()
    return status in ("up", "if-state-up", "if-oper-state-ready")


def parse_interfaces(xml_text):
    """
    Returns one dict per interface:
    name, description, ip, admin_up, oper_up, admin_status, oper_status,
    speed_mbps, in_errors, out_errors, rx_kbps, tx_kbps
    """
    root = _root(xml_text)
    result = []
    for intf in root.iterfind(".//{*}interface"):
        name = _text(intf, "name")
        if not name:
            continue
        stats = intf.find("{*}statistics")
        if stats is None:
            stats = ET.Element("statistics")   # empty: all counters default to 0
        admin = _text(intf, "admin-status", "unknown")
        oper = _text(intf, "oper-status", "unknown")
        result.append({
            "name": name,
            "description": _text(intf, "description"),
            "ip": _text(intf, "ipv4") or "-",
            "admin_status": admin,
            "oper_status": oper,
            "admin_up": _is_up(admin),
            "oper_up": _is_up(oper),
            "speed_mbps": _int(intf, "speed") // 1_000_000,
            "in_errors": _int(stats, "in-errors"),
            "out_errors": _int(stats, "out-errors"),
            "rx_kbps": _int(stats, "rx-kbps"),
            "tx_kbps": _int(stats, "tx-kbps"),
        })
    return result


# ---------------------------------------------------------------------------
# CPU (Cisco-IOS-XE-process-cpu-oper)
# ---------------------------------------------------------------------------
def parse_cpu(xml_text):
    """Returns {'five_seconds': %, 'one_minute': %, 'five_minutes': %}."""
    root = _root(xml_text)
    cpu = next(root.iterfind(".//{*}cpu-utilization"), None)
    if cpu is None:
        raise ValueError("No <cpu-utilization> in the reply.")
    return {
        "five_seconds": _int(cpu, "five-seconds"),
        "one_minute": _int(cpu, "one-minute"),
        "five_minutes": _int(cpu, "five-minutes"),
    }


# ---------------------------------------------------------------------------
# Memory (Cisco-IOS-XE-memory-oper)
# ---------------------------------------------------------------------------
def parse_memory(xml_text):
    """Returns one dict per memory pool: name, total, used, free (bytes), used_pct."""
    root = _root(xml_text)
    pools = []
    for pool in root.iterfind(".//{*}memory-statistic"):
        total = _int(pool, "total-memory")
        used = _int(pool, "used-memory")
        pools.append({
            "name": _text(pool, "name", "?"),
            "total": total,
            "used": used,
            "free": _int(pool, "free-memory"),
            "used_pct": round(used * 100 / total, 1) if total else 0.0,
        })
    return pools


# ---------------------------------------------------------------------------
# Everything together
# ---------------------------------------------------------------------------
@dataclass
class Snapshot:
    """One reading of the device's health."""
    hostname: str
    interfaces: list
    cpu: dict
    memory: list
    source: str = "live"                      # "live" or "demo"
    collected_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


def build_snapshot(raw, source="live"):
    """raw is the dict from netconf_client.fetch_raw() or load_samples()."""
    return Snapshot(
        hostname=parse_hostname(raw["hostname"]),
        interfaces=parse_interfaces(raw["interfaces"]),
        cpu=parse_cpu(raw["cpu"]),
        memory=parse_memory(raw["memory"]),
        source=source,
    )
