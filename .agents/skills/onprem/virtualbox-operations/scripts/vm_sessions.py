"""Correlate one Debian VM across two VirtualBox registries, procfs and systemd."""
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timedelta
import json
import os
import pwd
import re
import subprocess
import time
import xml.etree.ElementTree as ET

import automate as host
import lifecycle as ctl
from vbox_repair import xmlinfo
from lifecycle import require
from console_ui import say as print, ask as input, activity


class EvidenceError(ValueError):
    """A diagnostic safe to show without logging raw command output."""


def check(ok, message):
    if not ok:
        raise EvidenceError(message)


@contextmanager
def as_account(account):
    previous = ctl.owner
    try:
        ctl.owner = account
        yield
    finally:
        ctl.owner = previous


@activity("Checking VirtualBox registrations")
def inventory(account, uid, cfg):
    with as_account(account):
        def listed(kind):
            output = ctl.command(ctl.VBOX, "list", kind)
            return bool(re.search(r"\{" + re.escape(uid) + r"\}\s*$", output, re.M | re.I))

        registered = listed("vms")
        running = listed("runningvms")
        path = host.registry(account).get(uid)
        print("Account", account.pw_name, "| UID", account.pw_uid, "| registered", registered,
              "| running", running, "| configuration", path or "absent")
        check(registered == (path is not None) and (registered or not running),
                "Registry and VirtualBox disagree. Check account and session paths.")
        if not registered:
            return None
        check(path == cfg, "Same VM UUID refers to different configuration paths.")
        raw = ctl.command(ctl.VBOX, "showvminfo", uid, "--machinereadable")
        fields = dict((k, v.strip('"')) for k, _, v in (line.partition("=") for line in raw.splitlines()))
        state = fields.get("VMState")
        print("  VirtualBox state", state)
        check(fields.get("UUID", "").strip("{}").lower() == uid and fields.get("CfgFile") == str(cfg),
                "Live VM identity differs from selected settings.")
        check(state in ("running", "poweroff") and running == (state == "running"),
                "Unstable or conflicting VirtualBox state. Check the console and retry.")
        return state


def process_details(task, status, owner):
    """Read Linux process state and age without exposing the command line."""
    try:
        login = pwd.getpwuid(owner).pw_name
    except KeyError:
        login = "unknown"
    age = "unknown"
    try:
        # stat field 22 counts ticks since boot. The command can contain spaces.
        ticks = int((task/"stat").read_text().rsplit(")", 1)[1].split()[19])
        uptime = float((task.parent/"uptime").read_text().split()[0])
        age = str(timedelta(seconds=max(0, int(uptime - ticks/os.sysconf("SC_CLK_TCK")))))
    except (OSError, ValueError, IndexError):
        pass
    return f"user {login} | state {status.get('State', 'unknown').strip()} | elapsed {age}"


def open_vm_files(task):
    files = set()
    try:
        for descriptor in (task/"fd").iterdir():
            try:
                path = os.readlink(descriptor)
            except FileNotFoundError:
                continue
            if re.search(r"(?:\.vdi|\.vbox|/VBox\.log)(?: \(deleted\))?$", path, re.I):
                files.add(path)
    except OSError:
        print("Open VM files unverified for PID", task.name)
        return
    for path in sorted(files):
        print("  Open VM file", ascii(path))
    if not files:
        print("  No matching open VM files observed. This does not prove disk release.")


def journal_summary(uid):
    """Show only recognized event types and timestamps, never raw journal messages."""
    unit = ctl.name(uid) + ".service"
    print("Current boot service journal | last 25 entries | recognized events only")
    try:
        raw = ctl.command("/usr/bin/journalctl", "-b", "-u", unit, "-n", "25",
                          "--no-pager", "-o", "json", "--output-fields=MESSAGE")
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Service journal unavailable. Check host journal access.", kind="warn")
        return
    events = (
        ("VERR_VMX_IN_VMX_ROOT_MODE", "VT-x conflict"),
        ("VERR_SVM_IN_USE", "AMD-V conflict"),
        ("VBOX_E_INVALID_OBJECT_STATE", "VirtualBox session state error"),
        ("VERR_ACCESS_DENIED", "Access denied"),
        ("VERR_FILE_NOT_FOUND", "Missing file"),
        ("VERR_RESOURCE_BUSY", "Resource busy"),
        ("VERR_VM_DRIVER_NOT_INSTALLED", "Driver unavailable"),
        ("VERR_VD_IMAGE_READ_ONLY", "Read-only disk image"),
        ("VERR_DISK_FULL", "Disk full"),
        ("VERR_PDM_MEDIA_LOCKED", "Locked medium"),
        ("VBOX_E_INVALID_VM_STATE", "Invalid VM state"),
        ("VBOX_E_OBJECT_NOT_FOUND", "VirtualBox object unavailable"),
        ("ValueError: State not confirmed in time", "Timed out waiting for VM power state confirmation"),
        ("Active VM process despite offline state", "Inventory mismatch"),
        ("Permission denied", "Permission denied"),
        ("Failed with result", "Service failed"),
        ("Failed to start", "Startup failed"),
        ("Main process exited", "Service process exited"),
        ("Control process exited", "Service command exited"),
        ("Starting ", "Startup requested"),
        ("Finished ", "Service command finished"),
        ("Stopped ", "Service stopped"),
    )
    shown = 0
    for row in raw.splitlines():
        try:
            event = json.loads(row)
            if not isinstance(event, dict) or not isinstance(event.get("MESSAGE"), str):
                continue
            stamp = datetime.fromtimestamp(int(event["__REALTIME_TIMESTAMP"])/1e6).astimezone()
        except (ValueError, TypeError, KeyError, OverflowError, OSError):
            continue
        for marker, label in events:
            if marker in event["MESSAGE"]:
                code = marker if marker.startswith(("VERR_", "VBOX_")) else ""
                print(" ", stamp.isoformat(timespec="seconds"), label, code)
                shown += 1
                break
    if not shown:
        print("No recognized service events. Cause remains unverified.")


@activity("Checking VM processes")
def processes(uid, name, proc=Path("/proc")):
    matches = []
    for task in proc.glob("[0-9]*"):
        try:
            command = (task/"comm").read_text().strip()
            if command not in ("VBoxHeadless", "VirtualBoxVM", "VBoxSDL", "VBoxSVC"):
                continue
            status = dict(line.split(":", 1) for line in (task/"status").read_text().splitlines() if ":" in line)
            ids = status["Uid"].split()
            check(len(ids) >= 2, "Missing effective UID")
            owner = int(ids[1])
            args = (task/"cmdline").read_bytes().decode(errors="replace").split("\0")
            target = any(arg.strip("{}").lower() == uid or arg == name for arg in args if arg)
            if command != "VBoxSVC":
                check(any(args), "Unreadable VirtualBox process arguments.")
            print(command, "|", process_details(task, status, owner), "| UID", owner, "| PID", task.name, "| PPID", status["PPid"].strip(),
                  "|", "session manager" if command == "VBoxSVC" else "target" if target else "other")
            if command != "VBoxSVC" and target:
                matches.append((owner, task.name))
                open_vm_files(task)
        except (FileNotFoundError, ProcessLookupError):
            continue
    return matches


def service(uid):
    unit = ctl.name(uid) + ".service"
    keys = "LoadState,UnitFileState,ActiveState,SubState,Result,User,ControlGroup,NeedDaemonReload"
    raw = ctl.command(ctl.CTL, "show", unit, "--no-pager", "--property=" + keys)
    fields = dict(line.split("=", 1) for line in raw.splitlines() if "=" in line)
    print("Service", unit, *(k+"="+fields.get(k, "-") for k in keys.split(",")))
    return fields


def audit(uid, cfg, account, *, details=False, power=False):
    ctl.root_owner()
    ctl.name(uid)
    owner = cfg.stat().st_uid
    identifier, saved = xmlinfo(cfg)
    require(identifier == uid, "Settings file UUID mismatch")
    print("Session audit", uid, "| settings UID", owner, "| selected UID", account.pw_uid)
    if owner == 0 and account.pw_uid != 0:
        print("Root owns the settings. Run physical host option 17 with the intended owner to check repair eligibility.")
    errors = []

    def probe(label, fn, *args):
        try:
            return fn(*args)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError, ET.ParseError) as exc:
            reason = str(exc) if isinstance(exc, EvidenceError) else type(exc).__name__
            print(label, "unverified", reason)
            errors.append(label)

    accounts = {0: pwd.getpwuid(0), account.pw_uid: account}
    states = {key: probe(user.pw_name, inventory, user, uid, cfg) for key, user in accounts.items()}
    matches = probe("VM processes", processes, uid, saved["name"])
    unit = probe("systemd", service, uid)
    active = [key for key, state in states.items() if state == "running"]
    mismatch = matches is None or len(active) > 1 or [row[0] for row in matches] != active
    if details or errors or mismatch or unit.get("ActiveState") == "failed":
        journal_summary(uid)
    if errors or mismatch or unit.get("ActiveState") == "failed":
        print("On your usual workstation run ./start.sh > 3 Trusted client > 4 Guest availability.")
    if matches and not active and not errors:
        print("A VM process exists outside both running lists. Treat the guest as potentially live.",
              kind="warn")
    require(not errors, "Incomplete session evidence for " + ", ".join(errors) + ". Use the physical host root login.")
    require(owner == account.pw_uid, "Choose the Linux account owning the settings file (UID %d)." % owner)
    require(states[owner] is not None, "Selected owner has no matching registration")
    managed = host.service_check(uid, account)
    if managed:
        require(unit.get("LoadState") == "loaded" and unit.get("User") in (str(owner), account.pw_name),
                "Installed service and live service owner differ.")
        require(unit.get("NeedDaemonReload") != "yes", "Service definition changed. Review before shutdown.")
        require(unit.get("ActiveState") in ("active", "inactive", "failed"), "Service is transitioning.")
        require(unit["ActiveState"] != "active" or states[owner] == "running",
                "Service reports active without a matching owner session. Review the unit before recovery.")
    else:
        require(unit.get("LoadState") == "not-found", "Unexpected service. Review the loaded unit.")
    # This classification never authorizes a start, edit or automatic handoff.
    if (power and mismatch and not active and len(matches) == 1
            and matches[0][0] in accounts and states[matches[0][0]] == "poweroff"
            and states[owner] == "poweroff"):
        print("Detached process candidate. Disk and executable verification required.", kind="warn")
        return "detached", matches[0][1]
    require(not mismatch,
            "Process and VM inventories disagree. Check all sessions from the physical host. No automatic handoff. Use option 18 for guarded power recovery")
    if matches:
        group = unit.get("ControlGroup")
        if group:
            groups = (Path("/proc")/matches[0][1]/"cgroup").read_text().splitlines()
            member = any(line.endswith(":"+group) for line in groups)
            print("Target process in service control group", member)
            require(unit.get("ActiveState") != "active" or member,
                    "Active service and VM control group differ. Review the service before proceeding.")
    if len(accounts) == 2 and states[0] is not None:
        print("Shared registration. Keep routine operations under", account.pw_name)
    if active and active[0] != owner:
        print("Conflict confirmed. Root runs the guest while the selected owner reports poweroff.")
        return "handoff", matches[0][1]
    print("Owner session verified", states[owner])
    return states[owner], matches[0][1] if matches else None


def recover(uid, cfg, account, folder, evidence, restart_check):
    """One approved root-to-owner handoff. Never start a guest under root."""
    require(evidence[0] == "handoff" and account.pw_uid != 0, "No eligible handoff.")
    root = pwd.getpwuid(0)
    print("Proposed handoff", uid, "| root PID", evidence[1], "to", account.pw_name, "|", cfg)
    print("One graceful shutdown and headless restart. No registration or ownership edits.")
    print("Requires a tested backup, recovery console and downtime. Failure may leave the guest off.")
    token = "HANDOFF " + uid
    if input("Type " + token + " to approve stop and restart, Enter cancels: ") != token:
        raise ValueError("Handoff cancelled. No shutdown requested.")
    restart_check()
    host.disk_check(cfg, account, running=True)
    require(Path("/dev/vboxdrv").is_char_device(), "VirtualBox device unavailable.")
    unit = host.service_check(uid, account)
    if unit:
        require(unit.read_text() == ctl.unit_text(uid, str(cfg), account.pw_dir, account.pw_uid),
                "Managed service differs from the selected owner or configuration.")
        require(ctl.paths(uid)[1].is_file(), "Missing installed service helper")
    require(audit(uid, cfg, account) == evidence, "Running session changed before handoff.")
    with as_account(root):
        live = ctl.check_state(uid, str(cfg))
        require(live["VMState"] == "running" and live.get("acpi") == "on", "Root session or ACPI unavailable.")
        snapshot = folder/(str(time.time_ns())+".pre-handoff.vbox")
        snapshot.write_bytes(cfg.read_bytes())
        print("Configuration copy", snapshot)
        ctl.operate(uid, "stop", str(cfg))
    require(audit(uid, cfg, account) == ("poweroff", None), "Shutdown not confirmed across accounts.")
    require(host.check_config(uid, cfg, account)["VMState"] == "poweroff", "Owner state changed.")
    host.disk_check(cfg, account)
    restart_check()
    host.transition(uid, cfg, account, "start")
    require(audit(uid, cfg, account)[0] == "running", "Owner restart unverified. Inspect the console.")
    print("Handoff verified. Check guest services before a separate resource change.")
