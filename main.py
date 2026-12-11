"""
TeamNet - Device Health & Telemetry Alerting Dashboard
IT26210 (DEVASC) Alternative Assessment, Group 9

Run:
  python main.py                       one check of the live router
  python main.py --watch 30            check every 30 seconds until Ctrl+C
  python main.py --demo                use saved sample data (no router needed)
  python main.py --cpu 1               lower a threshold to force an alert (for demos)
  python main.py --no-webex            don't post to Webex
  python main.py --test-webex          only send a test message to the Webex room

Settings come from .env (copy .env.example) and thresholds.json.
"""

import argparse
import sys
import time

from rich.console import Console

from telemetry import alerts as alert_rules
from telemetry import config, netconf_client, parser, webex
from telemetry.dashboard import build_dashboard

console = Console()


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Device health & telemetry dashboard (NETCONF + Webex)")
    p.add_argument("--demo", action="store_true", help="use samples/ instead of the live router")
    p.add_argument("--watch", type=int, metavar="SECONDS", help="repeat every SECONDS until Ctrl+C")
    p.add_argument("--no-webex", action="store_true", help="don't send Webex messages")
    p.add_argument("--test-webex", action="store_true", help="send one test message to Webex and exit")
    p.add_argument("--cpu", type=int, help="override CPU 5-min threshold (%%)")
    p.add_argument("--mem", type=int, help="override memory threshold (%%)")
    p.add_argument("--errors", type=int, help="override interface error threshold")
    return p.parse_args(argv)


def get_snapshot(demo):
    if demo:
        return parser.build_snapshot(netconf_client.load_samples(), source="demo")
    return parser.build_snapshot(netconf_client.fetch_raw(config.device_settings()), source="live")


def run_once(args, thresholds, webex_cfg, last_keys):
    """One check. Returns the alert keys, so the next check can compare."""
    with console.status("Collecting telemetry over NETCONF..." if not args.demo else "Loading demo data..."):
        snap = get_snapshot(args.demo)
    found = alert_rules.check(snap, thresholds)
    console.print(build_dashboard(snap, thresholds, found))

    keys = alert_rules.alert_keys(found)
    if args.no_webex:
        return keys
    # Only message Webex when the set of problems changes, so the room isn't spammed.
    if keys and keys != last_keys:
        ok, info = webex.send_message(webex_cfg, webex.format_alerts(snap, found))
        console.print("[green]Webex alert sent.[/]" if ok else f"[red]Webex: {info}[/]")
    elif not keys and last_keys:
        ok, info = webex.send_message(webex_cfg, webex.format_all_clear(snap))
        console.print("[green]Webex all-clear sent.[/]" if ok else f"[red]Webex: {info}[/]")
    return keys


def current_thresholds(args):
    """thresholds.json, with any --cpu/--mem/--errors values on top.
    Called on every check, so in --watch mode an edited thresholds.json takes effect live."""
    thresholds = config.load_thresholds()
    for arg, key in (("cpu", "cpu_five_min_pct"), ("mem", "memory_used_pct"), ("errors", "interface_errors")):
        if getattr(args, arg) is not None:
            thresholds[key] = getattr(args, arg)
    return thresholds


def main(argv=None):
    args = parse_args(argv)
    config.load_dotenv()
    thresholds = current_thresholds(args)
    webex_cfg = config.webex_settings()

    if args.test_webex:
        ok, info = webex.send_message(webex_cfg, "✅ TeamNet telemetry dashboard: Webex connection test.")
        console.print("[green]Test message sent.[/]" if ok else f"[red]Webex: {info}[/]")
        return 0 if ok else 1

    last_keys = frozenset()
    try:
        while True:
            try:
                thresholds = current_thresholds(args)
                last_keys = run_once(args, thresholds, webex_cfg, last_keys)
            except netconf_client.NetconfError as e:
                console.print(f"[bold red]NETCONF error:[/] {e}")
                if not args.watch:
                    return 2
            if not args.watch:
                return 0
            console.print(f"[dim]Next check in {args.watch}s (Ctrl+C to stop)[/]")
            time.sleep(args.watch)
    except KeyboardInterrupt:
        console.print("Stopped.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
