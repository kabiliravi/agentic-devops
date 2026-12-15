"""Owner-aware, read-only VM performance dashboard for the Debian host."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html import escape
from ipaddress import IPv4Address
import json
import math
import os
from pathlib import Path
if os.name == "posix":
    import pwd
import re
import shutil
import socket
from statistics import mean
import subprocess
import sys
import time
import uuid

from application_health import ssh_options, ssh_target
import navigation as nav
import prompt_defaults as hints
from console_ui import activity, ask, say, unicode_ok, terminal
import health_probe

MENU = {
    "1": ("📊", "All checks", tuple(health_probe.READERS) + ("Latency",)),
    "2": ("🌐", "Network traffic, errors and drops", ("Network",)),
    "3": ("⏱️", "Network latency and SSH greeting", ("Latency",)),
    "4": ("💽", "Disk I/O, latency and filesystem space", ("Disk",)),
    "5": ("📈", "CPU usage, I/O wait and steal", ("CPU",)),
    "6": ("🧠", "Memory and swap", ("Memory",)),
}


def selection():
    nav.location("Physical host", "11 Diagnostics", "3 VM health dashboard")
    for key, (icon, label, _) in MENU.items():
        say(key, label, icon=icon)
    say("0 Return without sampling", icon="🔙")
    while True:
        reply = nav.read("Health check (Enter cancels): ", "diagnostics")
        if reply in ("", "0"):
            return ()
        if reply in MENU:
            return MENU[reply][2]
        say("Choose a displayed number.", kind="warn")


def owner_view(uid, data):
    # Root may have a second registration that says poweroff while the owner runs it.
    from vm_sessions import inventory
    cfg = Path(data["CfgFile"])
    owner = pwd.getpwuid(cfg.stat().st_uid)
    state = data.get("VMState")
    if os.geteuid() != owner.pw_uid:
        if os.geteuid() != 0:
            raise ValueError("Reopen option 11 as the settings owner.")
        state = inventory(owner, uid, cfg)
    if state != "running":
        raise ValueError("Owner inventory is not running. Live checks skipped. Use option 17 to verify sessions before any start.")
    return owner.pw_name


def endpoint(default=""):
    while True:
        value = hints.prompt("Guest SSH username@IPv4", default)
        if not value:
            return None
        try:
            user, address = ssh_target(value).split("@")
            return user, str(IPv4Address(address))
        except ValueError:
            say("Enter the guest login and IPv4 address together.", kind="warn")


def validated_rows(item, sections):
    if not isinstance(item["errors"], list) or not isinstance(item["rows"], list):
        raise ValueError("Invalid health counters")
    rows = []
    notes = []
    for section, label, unit, values in item["rows"]:
        if (section not in sections or not isinstance(values, list) or not 1 <= len(values) <= 5
                or not all(isinstance(x, (float, int)) and math.isfinite(x) and x >= 0 for x in values)
                or not all(isinstance(s, str) and s.isascii() and s.isprintable() for s in (label, unit))):
            raise ValueError
        rows.append((section, label, unit, values))
    for section in sections:
        if section in item["errors"] or not any(r[0] == section for r in rows):
            notes.append(section + " sample incomplete or unavailable")
    if "Disk" in sections:
        if not any(r[2] == "IOPS" for r in rows):
            notes.append("No whole-disk I/O counters available")
        notes.append("Disk await includes only intervals with completed requests. Idle requests have no latency sample.")
    return rows, notes


def collect(uid, data, login, groups):
    user, address = login
    macs = [value.lower() for key, value in data.items()
            if re.fullmatch(r"macaddress[0-9]+", key) and re.fullmatch(r"[0-9A-Fa-f]{12}", value)]
    sections = [key for key in health_probe.READERS if key in groups]
    args = ["ssh", "-T", *ssh_options(True), "-oHostName=" + address, "-p", "22",
            "--", ssh_target(user + "@" + address), "python3", "-I", "-", str(uuid.UUID(uid)),
            ",".join(macs) or "-", ",".join(sections) or "-"]
    say("Checking guest identity over trusted SSH. Live counter samples take five seconds.")
    # SSH owns its password prompt on /dev/tty. No sudo or password handling here.
    result = subprocess.run(args, input=Path(health_probe.__file__).read_bytes(),
                            stdout=subprocess.PIPE, timeout=100,
                            env=dict(os.environ, SSH_ASKPASS_REQUIRE="never"))
    if result.returncode == 42:
        raise ValueError("Guest identity check failed. Verify DMI UUID or the configured NIC MAC.")
    if result.returncode:
        raise ValueError("Guest SSH or Python failed. Check trusted host key, login and guest Python 3.")
    try:
        item = json.loads(result.stdout)
        if item["match"] not in ("DMI UUID", "NIC MAC"):
            raise ValueError
        rows, notes = validated_rows(item, sections)
        if not isinstance(item["name"], str):
            raise ValueError
        short = item["name"].split(".")[0]
        if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,62}", short):
            hints.remember(uid, hostname=short)
        return ascii(item["name"]), item["match"], rows, notes
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid guest health response. Verify guest Python and SSH shell output.") from exc


def ping(address):
    if not shutil.which("ping"):
        return [], ["ICMP skipped. Host ping utility unavailable."]
    try:
        result = subprocess.run(["ping", "-n", "-c", "5", "-W", "1", "-i", "0.4", address],
                                capture_output=True, text=True, env=dict(os.environ, LC_ALL="C"), timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        return [], ["ICMP unavailable or timed out."]
    replies = [float(v) for v in re.findall(r"time=([0-9]+(?:[.][0-9]+)?) ms", result.stdout)][:5]
    if not replies:
        return [], ["ICMP unavailable or filtered. TCP and SSH are measured separately."]
    notes = [f"ICMP replies {len(replies)}/5. Missing replies can include filtering."]
    if len(replies) > 1:
        changes = [abs(b-a) for a, b in zip(replies, replies[1:])]
        notes.append(f"Mean change between successive round trips {mean(changes):.2f} ms.")
    return [("Latency", "ICMP round trip", "ms", replies)], notes


def latency(address):
    connect, greeting = [], []
    for attempt in range(5):
        if attempt:
            time.sleep(0.25)
        try:
            start = time.monotonic()
            with socket.create_connection((address, 22), timeout=2) as sock:
                opened = time.monotonic()
                connect.append((opened-start)*1000)
                banner = b""
                while len(banner) < 255 and b"\n" not in banner:
                    remaining = 2 - (time.monotonic() - opened)
                    if remaining <= 0:
                        break
                    sock.settimeout(remaining)
                    chunk = sock.recv(255 - len(banner))
                    if not chunk:
                        break
                    banner += chunk
                if banner.startswith(b"SSH-") and b"\n" in banner:
                    greeting.append((time.monotonic()-opened)*1000)
        except OSError:
            continue
    rows = []
    for label, values in (("TCP connect", connect), ("SSH greeting after connect", greeting)):
        if values:
            rows.append(("Latency", label, "ms", values))
    notes = [f"Host to guest TCP/22 reached {len(connect)}/5 times. SSH greetings received {len(greeting)}/5."]
    ping_rows, ping_notes = ping(address)
    return ping_rows + rows, notes + ping_notes


STYLE = """
body{font:16px system-ui;background:#f1f5f9;color:#142941;max-width:1040px;margin:auto;padding:3vw}
h1{margin-bottom:4px}h2{margin:28px 0 8px}section{background:white;border-radius:12px;overflow:auto}
table{width:100%;border-collapse:collapse;text-align:right;font-variant-numeric:tabular-nums}
th,td{padding:10px;border-bottom:1px solid #e2e8f0;white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{color:#47617e}svg{vertical-align:middle}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:18px 0}
article{border-radius:12px;padding:16px;color:white;background:#143554}
article strong{display:block;font-size:26px;color:#7cf3d2;margin-top:6px}
small{color:#47617e}p{overflow-wrap:anywhere}
"""


def dashboard(path, title, subtitle, rows, notes, subject="Guest"):
    html = ['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
            '<title>VM health</title><style>' + STYLE + '</style>',
            '<h1>' + escape(title) + '</h1><p>' + escape(subtitle) + '</p>',
            '<small>Bars run oldest to newest. Percentages use 0–100. Other rows scale to their own peak.</small>']
    highlights = ("CPU busy", "RAM used", "Root filesystem used", "ICMP round trip", "TCP connect")
    html.append('<div class="cards">')
    for section, label, unit, values in rows:
        if section.startswith("Host "):
            continue
        if label in highlights:
            html.append(f"<article>Avg {escape(label)}<strong>{mean(values):.2f} {escape(unit)}</strong></article>")
        if section == "Network" and unit == "events/s" and max(values) > 0:
            notes.append(f"Review {label}. The counter increased during sampling.")
    html.append("</div>")
    say(title, kind="title")
    say(subtitle)
    say("Trend | average | peak | samples. Percent scale 0-100. Other trends use each row's peak.")
    levels = "▁▂▃▄▅▆▇█" if terminal(sys.stdout) and unicode_ok(sys.stdout) else ".:-=+*#@"
    for section in (*health_probe.READERS, "Latency", *("Host " + k for k in health_probe.READERS)):
        group = [row for row in rows if row[0] == section]
        if not group:
            continue
        heading = subject + " " + section if section in health_probe.READERS else section
        say(heading, kind="title")
        html.append(f"<h2>{heading}</h2><section><table><tr><th>Metric</th><th>Trend</th>"
                    "<th>Average</th><th>Peak</th><th>Samples</th></tr>")
        for _, label, unit, values in group:
            peak = max(values)
            scale = 100 if unit == "%" else peak or 1
            fractions = [min(1, v/scale) for v in values]
            trend = "".join(levels[round(7*f)] if f else " " for f in fractions)
            avg = mean(values)
            say(f"{label:27} [{trend:5}] {avg:8.2f} {peak:8.2f} {unit}  n={len(values)}")
            bars = "".join(f'<rect x="{i*20}" y="{32-f*32:.2f}" width="15" height="{f*32:.2f}" rx="2"/>'
                           for i, f in enumerate(fractions))
            detail = ", ".join(f"{x:.2f}" for x in values)
            html.append(f'<tr><td>{escape(label)} ({escape(unit)})</td><td>'
                        f'<svg width="100" height="32" fill="#087f82"><title>{detail}</title>{bars}</svg>'
                        f'</td><td>{avg:.2f}</td><td>{peak:.2f}</td><td>{len(values)}</td></tr>')
        html.append("</table></section>")
    for note in notes:
        say(note)
        html.append("<p>" + escape(note) + "</p>")
    with open(path, "x", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as out:
        out.write("\n".join(html))
    say("Private HTML dashboard on this machine", path)


def run(uid, data, logfile):
    groups = selection()
    if not groups:
        return
    owner = owner_view(uid, data)
    if not shutil.which("ssh"):
        raise ValueError("SSH client missing. Use T in the launcher.")
    say("Selected owner", owner, "| configured CPUs", data.get("cpus"), "| RAM MiB", data.get("memory"))
    login = endpoint(hints.destination(uid, data, numeric=True))
    if not login:
        return
    name, match, rows, notes = collect(uid, data, login, groups)
    hints.connected(uid, "@".join(login))
    if "Latency" in groups:
        label = "Timing TCP, SSH and optional ICMP"
        if len(groups) > 1:
            label += " and sampling the physical host"
        with activity(label), ThreadPoolExecutor(1) as pool:
            host = pool.submit(health_probe.sample, tuple(health_probe.READERS)) if len(groups) > 1 else None
            timings, details = latency(login[1])
            rows.extend(timings)
            notes.extend(details)
            if host:
                sample = host.result()
                for section, label, unit, values in sample["rows"]:
                    rows.append(("Host " + section, label, unit, values))
                notes.extend("Host " + key + " unavailable" for key in sample["errors"])
                notes.append("Host counters cover the physical server after the guest sample. Host filesystem means /.")
    if not rows:
        notes.append("No measurements available. Review the skipped checks before drawing conclusions.")
    subtitle = f"{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %Z} | {uid} | Guest {name} | Matched {match}"
    dashboard(logfile.with_suffix(".health.html"), "VM health | " + ascii(data["name"]), subtitle, rows, notes)
