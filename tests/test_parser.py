"""
Tests for parser.py - turning NETCONF XML into Python data.

They use the saved router replies in samples/, so no router is needed.
"""

import pytest

from telemetry import netconf_client, parser

RAW = netconf_client.load_samples()


def test_hostname():
    """TC-01: hostname is read from the running config reply."""
    assert parser.parse_hostname(RAW["hostname"]) == "Cat8kv-Sandbox"


def test_interfaces_count_and_fields():
    """TC-02: every interface is found, with name, IP and speed in Mb/s."""
    intfs = parser.parse_interfaces(RAW["interfaces"])
    assert [i["name"] for i in intfs] == ["GigabitEthernet1", "GigabitEthernet2", "GigabitEthernet3", "Loopback0"]
    g1 = intfs[0]
    assert g1["ip"] == "10.10.20.48"
    assert g1["speed_mbps"] == 1000
    assert g1["rx_kbps"] == 42


def test_interface_up_down_states():
    """TC-03: IOS XE status words are turned into simple up/down flags."""
    intfs = {i["name"]: i for i in parser.parse_interfaces(RAW["interfaces"])}
    assert intfs["GigabitEthernet1"]["admin_up"] and intfs["GigabitEthernet1"]["oper_up"]
    assert intfs["GigabitEthernet2"]["admin_up"] and not intfs["GigabitEthernet2"]["oper_up"]
    assert not intfs["GigabitEthernet3"]["admin_up"]


def test_interface_errors():
    """TC-04: error counters are read from <statistics>."""
    g2 = parser.parse_interfaces(RAW["interfaces"])[1]
    assert (g2["in_errors"], g2["out_errors"]) == (87, 31)


def test_interface_missing_statistics_defaults_to_zero():
    """TC-05: an interface with no <statistics> block doesn't crash the parser."""
    xml = ('<data><interfaces xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-interfaces-oper">'
           '<interface><name>Tunnel0</name><admin-status>up</admin-status>'
           '<oper-status>up</oper-status></interface></interfaces></data>')
    t0 = parser.parse_interfaces(xml)[0]
    assert t0["in_errors"] == 0 and t0["oper_up"] and t0["ip"] == "-"


def test_cpu():
    """TC-06: CPU percentages for 5 s, 1 min and 5 min."""
    assert parser.parse_cpu(RAW["cpu"]) == {"five_seconds": 12, "one_minute": 9, "five_minutes": 7}


def test_cpu_missing_raises():
    """TC-07: a reply without CPU data gives a clear error, not a crash later."""
    with pytest.raises(ValueError):
        parser.parse_cpu("<data/>")


def test_memory_pools_and_percent():
    """TC-08: memory pools with used % rounded to 1 decimal."""
    pools = {p["name"]: p for p in parser.parse_memory(RAW["memory"])}
    assert pools["Processor"]["used_pct"] == 23.0
    assert pools["lsmpi_io"]["used_pct"] == 100.0


def test_invalid_xml():
    """TC-09: garbage input raises ValueError with a readable message."""
    with pytest.raises(ValueError, match="not valid XML"):
        parser.parse_interfaces("<oops")


def test_build_snapshot():
    """TC-10: all four replies combine into one Snapshot."""
    snap = parser.build_snapshot(RAW, source="demo")
    assert snap.hostname == "Cat8kv-Sandbox"
    assert snap.source == "demo"
    assert len(snap.interfaces) == 4 and snap.cpu["five_minutes"] == 7
