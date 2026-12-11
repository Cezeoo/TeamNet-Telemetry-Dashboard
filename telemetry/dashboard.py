"""
dashboard.py - Coloured terminal dashboard (owner: Gavin)

Uses the "rich" library to draw tables and coloured panels in the terminal.
build_dashboard() returns a rich object; main.py prints it.
Green = healthy, yellow = warning, red = critical.
"""

from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .alerts import CRITICAL


def _pct_colour(value, limit):
    if value >= limit:
        return "bold red"
    if value >= limit * 0.75:
        return "yellow"
    return "green"


def _bar(pct, width=20):
    filled = int(round(pct / 100 * width))
    return "█" * filled + "░" * (width - filled)


def resource_table(snapshot, thresholds):
    t = Table(title="Resources", title_style="bold", expand=True)
    t.add_column("Metric")
    t.add_column("Usage", justify="right")
    t.add_column("", no_wrap=True)
    t.add_column("Limit", justify="right")

    cpu_limit = thresholds["cpu_five_min_pct"]
    for label, key in (("CPU 5 sec", "five_seconds"), ("CPU 1 min", "one_minute"), ("CPU 5 min", "five_minutes")):
        v = snapshot.cpu[key]
        style = _pct_colour(v, cpu_limit) if key == "five_minutes" else "cyan"
        t.add_row(label, Text(f"{v}%", style=style), Text(_bar(v), style=style),
                  f"{cpu_limit}%" if key == "five_minutes" else "")

    mem_limit = thresholds["memory_used_pct"]
    watched = thresholds.get("memory_pools", ["Processor"])
    for pool in snapshot.memory:
        v = pool["used_pct"]
        if pool["name"] in watched:
            style, limit = _pct_colour(v, mem_limit), f"{mem_limit}%"
        else:
            style, limit = "dim", "not watched"
        t.add_row(f"Memory: {pool['name']}", Text(f"{v}%", style=style), Text(_bar(v), style=style), limit)
    return t


def interface_table(snapshot, thresholds):
    t = Table(title="Interfaces", title_style="bold", expand=True)
    for col in ("Interface", "IPv4", "Admin", "Oper", "Speed", "Rx kbps", "Tx kbps", "Errors"):
        t.add_column(col, justify="right" if col in ("Speed", "Rx kbps", "Tx kbps", "Errors") else "left")
    err_limit = thresholds["interface_errors"]
    for i in snapshot.interfaces:
        admin = Text("up", style="green") if i["admin_up"] else Text("down", style="dim")
        if i["oper_up"]:
            oper = Text("up", style="green")
        elif i["admin_up"]:
            oper = Text("DOWN", style="bold red")      # enabled but down = problem
        else:
            oper = Text("down", style="dim")           # shut down on purpose
        errors = i["in_errors"] + i["out_errors"]
        t.add_row(i["name"], i["ip"], admin, oper,
                  f"{i['speed_mbps']} Mb" if i["speed_mbps"] else "-",
                  str(i["rx_kbps"]), str(i["tx_kbps"]),
                  Text(str(errors), style="yellow" if errors >= err_limit else ""))
    return t


def alerts_panel(alerts):
    if not alerts:
        return Panel(Text("No alerts. Device is healthy.", style="green"), title="Alerts", border_style="green")
    lines = Text()
    for a in alerts:
        lines.append(f"{a.severity:<9}", style="bold red" if a.severity == CRITICAL else "bold yellow")
        lines.append(f"{a.message}\n")
    return Panel(lines, title=f"Alerts ({len(alerts)})", border_style="red")


def build_dashboard(snapshot, thresholds, alerts):
    source = Text(" LIVE ", style="bold white on green") if snapshot.source == "live" \
        else Text(" DEMO DATA ", style="bold black on yellow")
    header = Text.assemble(("Device: ", "bold"), (snapshot.hostname, "bold cyan"),
                           "   ", (snapshot.collected_at, "dim"), "   ", source)
    return Group(
        Panel(header, title="TeamNet · Device Health & Telemetry", border_style="cyan"),
        resource_table(snapshot, thresholds),
        interface_table(snapshot, thresholds),
        alerts_panel(alerts),
    )
