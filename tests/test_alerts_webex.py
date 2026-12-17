"""
Tests for alerts.py, webex.py, netconf_client.py and main.py.

Webex and the router are replaced with mocks (fake objects), so these tests
never send real messages or open real connections.
"""

from unittest.mock import MagicMock, patch

import pytest
import requests

import main
from telemetry import alerts, config, netconf_client, parser, webex

TH = dict(config.DEFAULT_THRESHOLDS)
SNAP = parser.build_snapshot(netconf_client.load_samples(), source="demo")
WEBEX_OK = config.WebexSettings(token="t", room_id="r")


# ---------- alerts ----------

def test_sample_data_alerts():
    """TC-11: sample data -> Gi2 enabled-but-down and Gi2 errors (118 >= 100). Gi3 is shut, so ignored."""
    found = alerts.check(SNAP, TH)
    assert alerts.alert_keys(found) == {"link:GigabitEthernet2", "errors:GigabitEthernet2"}


def test_cpu_threshold_breach():
    """TC-12: lowering the CPU limit below the reading raises a CRITICAL alert."""
    found = alerts.check(SNAP, {**TH, "cpu_five_min_pct": 5})
    cpu = [a for a in found if a.key == "cpu"]
    assert cpu and cpu[0].severity == alerts.CRITICAL


def test_memory_only_watched_pools():
    """TC-13: lsmpi_io is ~100% full by design and is NOT alerted; Processor is when over the limit."""
    assert not [a for a in alerts.check(SNAP, TH) if a.key.startswith("memory")]
    found = alerts.check(SNAP, {**TH, "memory_used_pct": 20})
    assert "memory:Processor" in alerts.alert_keys(found)
    assert "memory:lsmpi_io" not in alerts.alert_keys(found)


def test_healthy_device_has_no_alerts():
    """TC-14: with high limits and all interfaces up, there are no alerts."""
    healthy = parser.Snapshot("R1", [i for i in SNAP.interfaces if i["oper_up"]], SNAP.cpu, SNAP.memory)
    assert alerts.check(healthy, TH) == []


# ---------- webex ----------

def test_webex_not_configured():
    """TC-15: no token/room -> clear message, no HTTP request."""
    with patch("telemetry.webex.requests.post") as post:
        ok, info = webex.send_message(config.WebexSettings("", ""), "hi")
    assert not ok and "not set" in info
    post.assert_not_called()


@patch("telemetry.webex.requests.post")
def test_webex_success_sends_bearer_token(post):
    """TC-16: a 200 reply -> success; request uses Bearer auth, roomId and markdown."""
    post.return_value = MagicMock(status_code=200, json=lambda: {"id": "msg123"})
    ok, info = webex.send_message(WEBEX_OK, "**hello**")
    assert ok and info == "msg123"
    kwargs = post.call_args.kwargs
    assert kwargs["headers"]["Authorization"] == "Bearer t"
    assert kwargs["json"] == {"roomId": "r", "markdown": "**hello**"}
    assert post.call_args.args[0] == "https://webexapis.com/v1/messages"


@pytest.mark.parametrize("code,text", [(401, "token"), (404, "Room not found"), (500, "HTTP 500")])
@patch("telemetry.webex.requests.post")
def test_webex_error_codes(post, code, text):
    """TC-17: 401, 404 and other errors give readable reasons."""
    post.return_value = MagicMock(status_code=code)
    ok, info = webex.send_message(WEBEX_OK, "x")
    assert not ok and text in info


@patch("telemetry.webex.requests.post", side_effect=requests.ConnectionError())
def test_webex_network_error_does_not_raise(post):
    """TC-18: no internet -> (False, reason), never an exception."""
    ok, info = webex.send_message(WEBEX_OK, "x")
    assert not ok and "could not reach" in info


def test_alert_message_format():
    """TC-19: the Webex message names the device and every alert."""
    msg = webex.format_alerts(SNAP, alerts.check(SNAP, TH))
    assert "Cat8kv-Sandbox" in msg and "GigabitEthernet2" in msg and "2 issue(s)" in msg


# ---------- netconf client ----------

def test_fetch_without_credentials():
    """TC-20: missing username/password -> NetconfError before any connection."""
    with pytest.raises(netconf_client.NetconfError, match="not set"):
        netconf_client.fetch_raw(config.DeviceSettings("h", 830, "", ""))


def test_fetch_uses_netconf_port_and_filters():
    """TC-21: connects on 830 with iosxe params and sends the three oper filters."""
    fake_m = MagicMock()
    fake_m.get.return_value.xml = "<data/>"
    fake_m.get_config.return_value.xml = "<data/>"
    fake_mgr = MagicMock()
    fake_mgr.connect.return_value.__enter__.return_value = fake_m
    with patch.dict("sys.modules", {"ncclient": MagicMock(manager=fake_mgr), "ncclient.manager": fake_mgr,
                                    "ncclient.transport.errors": MagicMock(AuthenticationError=KeyError,
                                                                           SSHError=LookupError)}):
        raw = netconf_client.fetch_raw(config.DeviceSettings("router", 830, "u", "p"))
    assert set(raw) == {"hostname", "interfaces", "cpu", "memory"}
    kw = fake_mgr.connect.call_args.kwargs
    assert kw["port"] == 830 and kw["device_params"] == {"name": "iosxe"}
    sent = [c.kwargs["filter"][1] for c in fake_m.get.call_args_list]
    assert any("interfaces-oper" in f for f in sent) and any("process-cpu-oper" in f for f in sent)


# ---------- whole app ----------

def test_main_demo_run(capsys):
    """TC-22: `python main.py --demo --no-webex` prints the dashboard and exits 0."""
    assert main.main(["--demo", "--no-webex"]) == 0
    out = capsys.readouterr().out
    assert "Cat8kv-Sandbox" in out and "DEMO DATA" in out and "GigabitEthernet2" in out


def test_main_sends_webex_only_when_alerts_change():
    """TC-23: same alerts twice -> one Webex message; alerts cleared -> one all-clear."""
    args = main.parse_args(["--demo"])
    with patch("main.webex.send_message", return_value=(True, "id")) as send:
        keys = main.run_once(args, TH, WEBEX_OK, frozenset())
        main.run_once(args, TH, WEBEX_OK, keys)                     # unchanged -> no message
        main.run_once(args, {**TH, "interface_errors": 10**6, "memory_used_pct": 101},
                      WEBEX_OK, frozenset({"cpu"}))                 # link alert remains -> changed
    assert send.call_count == 2


def test_main_netconf_error_exit_code(capsys):
    """TC-24: router unreachable -> readable error and exit code 2."""
    with patch("main.netconf_client.fetch_raw", side_effect=netconf_client.NetconfError("boom")):
        assert main.main(["--no-webex"]) == 2
    assert "NETCONF error" in capsys.readouterr().out


def test_thresholds_reload_and_cli_override(tmp_path, monkeypatch):
    """TC-27: thresholds.json is re-read on each check, and --cpu still wins over the file."""
    import json
    import main
    monkeypatch.chdir(tmp_path)
    args = main.parse_args([])
    (tmp_path / "thresholds.json").write_text(json.dumps({"cpu_five_min_pct": 1}), encoding="utf-8")
    assert main.current_thresholds(args)["cpu_five_min_pct"] == 1
    (tmp_path / "thresholds.json").write_text(json.dumps({"cpu_five_min_pct": 80}), encoding="utf-8")
    assert main.current_thresholds(args)["cpu_five_min_pct"] == 80
    assert main.current_thresholds(main.parse_args(["--cpu", "5"]))["cpu_five_min_pct"] == 5
