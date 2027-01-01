"""Debian VM power operations. Forced stops are separate, explicitly selected actions."""
from ipaddress import IPv4Address
import os
from pathlib import Path
import select
import shlex
import sys
import signal
import socket
import subprocess
import time
from typing import NamedTuple
import uuid
import xml.etree.ElementTree as ET

import automate as host
import lifecycle as ctl
import vm_sessions as sessions
from vbox_repair import xmlinfo
from application_health import ssh_target
import navigation as nav
import prompt_defaults as hints
from console_ui import activity, ask as input, say as print
from lifecycle import require


HEADLESS = Path("/usr/lib/virtualbox/VBoxHeadless")


def guest_endpoint(default=""):
    while True:
        value = hints.prompt("Guest SSH alias or user@host", default)
        require(value, "Guest check cancelled")
        try:
            ssh_target(value)
            address = value.split("@")[-1]
            if address.replace(".", "").isdigit():
                IPv4Address(address)
                if "@" not in value:
                    print("Include the guest username before @ when using an IP address.")
                    continue
            return value
        except ValueError:
            print("Invalid SSH destination. Clear the line with Ctrl+U and re-enter the full address.")


def probe_error(result):
    detail = getattr(result, "stderr", "") or ""
    for marker, reason in (
        ("REMOTE HOST IDENTIFICATION HAS CHANGED", "SSH host key changed. Verify its fingerprint independently."),
        ("Host key verification failed", "SSH host key is untrusted. Verify its fingerprint independently."),
        ("Permission denied (publickey", "SSH key authentication failed for the guest account."),
        ("sudo:", "Guest noninteractive sudo failed. Check guest privileges."),
        ("Guest hardware UUID mismatch", "Guest UUID mismatch. Check the SSH destination."),
        ("Physical host name detected", "SSH reached the physical host."),
        ("Expected a virtual guest", "Virtual guest detection failed."),
        ("Could not resolve hostname", "SSH destination could not be resolved."),
        ("Connection refused", "Guest SSH connection refused."),
        ("Connection timed out", "Guest SSH connection timed out."),
        ("No route to host", "No route to the SSH destination."),
    ):
        if marker in detail:
            return reason
    return f"Guest identity unconfirmed (SSH exit {result.returncode}). Check SSH, sudo and guest UUID."


class TerminalLogin(NamedTuple):
    destination: str


class ShutdownUnconfirmed(ValueError):
    """A shutdown request might have reached the guest."""


def terminal_ssh(args,**options):
    # SSH reads the controlling terminal. Relay remote sudo prompts without
    # waiting for a newline. Keep only the last output line for verification.
    require(sys.stdin.isatty() and sys.stdout.isatty(), "Interactive SSH requires a terminal")
    tail = b""
    deadline = time.monotonic() + 180
    with subprocess.Popen(args, stdout=subprocess.PIPE, **options) as child:
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([child.stdout], [], [], remaining)[0]:
                    raise TimeoutError("Interactive SSH timed out")
                block = os.read(child.stdout.fileno(), 4096)
                if not block:
                    break
                sys.stdout.buffer.write(block)
                sys.stdout.buffer.flush()
                tail = (tail + block)[-512:]
            status = child.wait(timeout=max(0, deadline - time.monotonic()))
        finally:
            if child.poll() is None:
                child.kill()
    return subprocess.CompletedProcess(args, status, tail.decode(errors="replace"), "")


def guest(endpoint, action, uid, wait=False):
    interactive = isinstance(endpoint, TerminalLogin)
    if interactive:
        endpoint = endpoint.destination
    host_name = socket.gethostname()
    ssh_target(host_name)
    expected = str(uuid.UUID(uid))
    require(action in ("probe", "shutdown"), "Unknown guest action")
    args = ["/usr/bin/ssh", "-oStrictHostKeyChecking=yes", "-oClearAllForwardings=yes",
            "-oForwardAgent=no", "-oConnectTimeout=6"]
    payload = Path(__file__).with_name("guest_power.py").read_text()
    target = ssh_target(endpoint)
    if interactive:
        command = shlex.join(["sudo", "/usr/bin/python3", "-I", "-c", payload,
                              action, expected, host_name])
        if wait:
            input("Wait for guest SSH to be ready, then press Enter to verify CPUs: ")
        from skill_vault import login_run
        result = login_run(terminal_ssh,args + ["-tt", "-oBatchMode=no", "--", target, command],target)
    else:
        args += ["-T", "-oBatchMode=yes", "--", target, "sudo", "-n", "/usr/bin/python3",
                 "-I", "-", action, expected, host_name]
        deadline = time.monotonic() + 180
        with activity("Checking guest identity" if action == "probe" else "Requesting guest shutdown"):
            while True:
                result = subprocess.run(args, input=payload, capture_output=True, text=True, timeout=30)
                if result.returncode != 255 or not wait or action != "probe" or time.monotonic() >= deadline:
                    break
                time.sleep(4)
    lines = result.stdout.strip().splitlines()
    fields = lines[-1].split() if lines else []
    if (result.returncode or len(fields) != 3 or fields[:2] != ["VERIFIED", expected]
            or not fields[2].isdigit()):
        if action == "shutdown":
            raise ShutdownUnconfirmed("Shutdown unconfirmed. Do not repeat the request.")
        raise ValueError(probe_error(result))
    if not interactive:
        for line in lines[:-1]:
            print(line)
    print("Verified guest UUID", expected, "| CPUs visible to the guest probe", fields[2])
    return int(fields[2])


def disk_paths(uid, cfg):
    machine = ET.parse(cfg).find("{*}Machine")
    require(machine is not None and machine.get("uuid", "").strip("{}").lower() == uid,
            "VM UUID changed")
    require(machine.find(".//{*}Snapshot") is None and not machine.get("currentSnapshot"),
            "Snapshot-aware recovery required")
    media = {d.get("uuid"): d.get("location") for d in machine.findall(".//{*}HardDisk")}
    paths = []
    for device in machine.findall("{*}Hardware//{*}AttachedDevice[@type='HardDisk']"):
        image = device.find("{*}Image")
        loc = media.get(image.get("uuid")) if image is not None else None
        require(loc, "Cannot identify attached disk")
        path = (cfg.parent/loc).resolve(strict=True)
        require(path.is_file() and path.parent == cfg.parent and path.suffix.lower() == ".vdi",
                "Recovery requires dedicated local VDI files")
        paths.append(path)
    require(paths, "No attached VDI")
    return paths


def identify(task, uid, cfg, account):
    """Corroborate executable, exact --startvm argument, UID and open disk inodes."""
    exe = HEADLESS
    require(exe.stat().st_uid == 0 and not exe.stat().st_mode & 0o022 and
            (task/"exe").samefile(exe), "Expected the installed VBoxHeadless executable")
    fields = dict(line.split(":", 1) for line in (task/"status").read_text().splitlines() if ":" in line)
    owner = int(fields["Uid"].split()[1])
    require(owner in (0, account.pw_uid), "Unexpected process owner")
    args = (task/"cmdline").read_bytes().decode(errors="replace").split("\0")
    targets = [args[i+1] for i, arg in enumerate(args[:-1]) if arg == "--startvm"]
    require(len(targets) == 1 and targets[0].strip("{}").lower() == uid, "No exact --startvm UUID match")
    opened = set()
    for fd in (task/"fd").iterdir():
        try:
            meta = fd.stat()
            opened.add((meta.st_dev, meta.st_ino))
        except FileNotFoundError:
            continue
    disks = disk_paths(uid, cfg)
    for disk in disks:
        info = disk.stat()
        require((info.st_dev, info.st_ino) in opened, "Target does not hold the expected virtual disk")
    stamp = (task/"stat").read_text().rsplit(")", 1)[1].split()[19]
    return owner, stamp, tuple(disks)


def confirm(token):
    while True:
        answer = input("Type "+token+" to proceed, Enter cancels: ")
        if answer == token:
            return
        require(answer, "Cancelled")
        if answer.upper() in ("B", "M"):
            raise nav.Jump(nav.PARENT if answer.upper() == "B" else nav.MAIN)
        print("Confirmation did not match. Try again or press Enter to cancel.")


def offline(uid, cfg, account):
    require(sessions.audit(uid, cfg, account) == ("poweroff", None), "Offline state unverified")
    data = host.check_config(uid, cfg, account)
    require(data["VMState"] == "poweroff", "Guest must be powered off")
    host.disk_check(cfg, account)
    print("Verified poweroff and disk release")
    return data


def wait_exit(fd, seconds):
    poll = select.poll()
    poll.register(fd, select.POLLIN)
    with activity("Waiting for the selected VM process to exit"):
        events = poll.poll(seconds*1000)
    require(any(key == fd and mask & select.POLLIN for key, mask in events),
            "Process exit unconfirmed. No escalation, change or restart. Repeat the session audit.")


def ready_to_start(uid, cfg, account, restart_check):
    require(Path("/dev/vboxdrv").is_char_device(), "VirtualBox device unavailable")
    unit = host.service_check(uid, account)
    if unit:
        require(ctl.paths(uid)[1].is_file() and
                unit.read_text() == ctl.unit_text(uid, str(cfg), account.pw_dir, account.pw_uid),
                "Boot helper or service definition differs. Check before stopping.")
    restart_check()


def start(uid, cfg, account, restart_check, expected=None, endpoint=None):
    data = offline(uid, cfg, account)
    if expected is not None:
        require(data["cpus"] == expected, "Offline CPU count changed")
    ready_to_start(uid, cfg, account, restart_check)
    live = host.transition(uid, cfg, account, "start")
    require(sessions.audit(uid, cfg, account)[0] == "running" and live["cpus"] == data["cpus"],
            "Owner or CPU count unconfirmed after boot. Do not repeat the start.")
    print("Verified owner start with", live["cpus"], "vCPUs")
    if endpoint:
        require(guest(endpoint, "probe", uid, wait=True) == int(live["cpus"]),
                "Guest CPU visibility differs. Review the running VM before continuing.")
    print("Check applications from the usual workstation using 3 then 4.")


def save_settings(cfg, folder):
    snapshot = folder/(str(time.time_ns())+".pre-stop.vbox")
    with snapshot.open("xb") as out:
        out.write(cfg.read_bytes())
    print("Saved settings copy", snapshot)


def emergency(uid, cfg, account, evidence, fd, task, identity, choice, folder):
    method = {"5": "POWEROFF", "6": "SIGTERM", "7": "SIGKILL"}[choice]
    require(choice != "5" or evidence[0] == "running", "VirtualBox does not control this session")
    print("WARNING", method, "abruptly interrupts production. Unsaved work may be lost permanently.")
    print("Guest filesystems and databases may be corrupted. No automatic restart or CPU change.")
    print("Use only after graceful recovery failed, with a tested backup and console access.")
    confirm("ACCEPT DATA LOSS")
    confirm(f"{method} {uid} {task.name}")
    require(sessions.audit(uid, cfg, account, power=True) == evidence, "VM session changed")
    require(identify(task, uid, cfg, account) == identity, "VM process changed")
    save_settings(cfg, folder)
    if choice == "5":
        require(ctl.check_state(uid, str(cfg))["VMState"] == "running", "Owner session unavailable")
        ctl.command(ctl.VBOX, "controlvm", uid, "poweroff", timeout=60)
    else:
        signal.pidfd_send_signal(fd, signal.SIGTERM if choice == "6" else signal.SIGKILL)
    wait_exit(fd, 30)
    print("Process exited. Treat this as an unclean stop. Check disks, service and recovery before boot.", kind="warn")
    offline(uid, cfg, account)


def power_menu():
    print("1 Graceful stop", icon="🛑")
    print("2 Graceful restart under settings owner", icon="🔄")
    print("3 Graceful stop, change vCPUs and start under settings owner", icon="🔧")
    print("4 Start an already powered-off VM", icon="🟢")
    print("5 Emergency VirtualBox hard power-off (tracked owner only)", kind="warn", icon="🚨")
    print("6 Emergency SIGTERM to verified VBoxHeadless", kind="warn", icon="⚠️")
    print("7 Last resort SIGKILL to verified VBoxHeadless", kind="error", icon="❌")
    print("0 Cancel", icon="🔙")


def run(uid, cfg, account, folder, restart_check, cpu_limit, ask_backup, preview):
    evidence = sessions.audit(uid, cfg, account, details=True, power=True)
    state, pid = evidence
    require(state != "handoff", "Root controls a registered running session. Use option 17 for handoff.")
    print("Target", socket.gethostname(), uid, cfg, "| intended owner", account.pw_name)
    raw = ctl.command(ctl.VBOX, "showvminfo", uid, "--machinereadable")
    data = {k: v.strip('"') for k, _, v in (line.partition("=") for line in raw.splitlines())}
    require(data.get("UUID", "").strip("{}").lower() == uid and data.get("CfgFile") == str(cfg),
            "Preview target changed")
    if state == "detached":
        data["VMState"] = "inventory offline, process present"
    else:
        require(data.get("VMState") == state, "Power state changed before preview")
    preview(uid, cfg, data)
    print("Guest interruption can cause lost work. Stop application writes and check recovery access.")
    power_menu()
    choice = nav.read("Choose power action: ", "physical host")
    if choice in ("", "0"):
        return
    require(choice in ("1", "2", "3", "4", "5", "6", "7"), "Unknown power action")
    print("Confirm an approved maintenance window, tested backup and working recovery console.")
    if choice == "4":
        require(state == "poweroff", "Start blocked by the session audit")
        print("Guest services will become reachable. Startup may fail.")
        confirm("START "+uid)
        start(uid, cfg, account, restart_check)
        return
    require(state in ("running", "detached") and pid, "Expected a single active guest")
    require(hasattr(os, "pidfd_open"), "Linux pidfd support required")
    if choice in ("6", "7"):
        require(hasattr(signal, "pidfd_send_signal"), "PID-bound signalling unavailable")
    fd = os.pidfd_open(int(pid))
    try:
        task = Path("/proc")/pid
        identity = identify(task, uid, cfg, account)
        print("Verified VBoxHeadless PID", pid, "| UID", identity[0], "| disks", *identity[2])
        if choice in ("5", "6", "7"):
            emergency(uid, cfg, account, evidence, fd, task, identity, choice, folder)
            return
        endpoint = None
        if state == "detached":
            print("Neither inventory controls this process. Verify the guest over trusted SSH.")
            endpoint = guest_endpoint(hints.destination(uid, data))
            print("1 Terminal (password or key)", icon="💻")
            print("2 Noninteractive key", icon="🔑")
            mode = input("SSH login (Enter cancels): ").strip()
            require(mode in ("1", "2"), "Guest check cancelled")
            if mode == "1":
                endpoint = TerminalLogin(endpoint)
            guest(endpoint, "probe", uid)
            hints.connected(uid, endpoint.destination if isinstance(endpoint, TerminalLogin) else endpoint)
        else:
            require(data.get("acpi") == "on", "ACPI unavailable")
        print("Graceful method", "guest SSH poweroff" if endpoint else "owner ACPI")
        print("Guest services will stop. A failed check can leave the VM offline.")
        host.disk_check(cfg, account, running=True)
        if choice in ("2", "3"):
            ready_to_start(uid, cfg, account, restart_check)
        plan = None
        if choice == "3":
            _, xml = xmlinfo(cfg)
            limit = cpu_limit()
            print("Saved vCPUs", xml["cpus"], "| host limit", limit)
            while True:
                raw = input("New total vCPUs (B back, M main): ").strip()
                if raw.upper() in ("B", "M"):
                    raise nav.Jump(nav.PARENT if raw.upper() == "B" else nav.MAIN)
                require(raw, "Cancelled")
                if raw.isascii() and raw.isdecimal() and len(raw) <= 9:
                    count = int(raw)
                    if 1 <= count <= limit and str(count) != xml["cpus"]:
                        break
                print("Choose a different total from 1 to", limit)
            require(data.get("cpus") == xml["cpus"] and data.get("cpuhotplug", "off") == "off",
                    "CPU inventory differs or hot-plug enabled")
            require(count == 1 or data.get("ioapic") == "on", "Multiple CPUs require I/O APIC")
            print("Proposed vCPU change", xml["cpus"], "->", count)
            plan = (xml["cpus"], str(count), ask_backup(), endpoint)
            print("Backup and CPU approval follow verified shutdown. The VM stays off on cancellation.")
        token = {"1": "STOP", "2": "RESTART", "3": "STOP FOR CPU"}[choice]
        confirm(token+" "+uid)
        require(sessions.audit(uid, cfg, account, power=True) == evidence, "VM session changed")
        require(identify(task, uid, cfg, account) == identity, "VM process changed")
        save_settings(cfg, folder)
        if endpoint:
            try:
                guest(endpoint, "shutdown", uid)
            except (ShutdownUnconfirmed, OSError, subprocess.SubprocessError):
                print("SSH shutdown unconfirmed. Checking process and disk without retrying.")
                wait_exit(fd, 180)
                offline(uid, cfg, account)
                raise ValueError("VM verified offline. Review shutdown before using 16 to edit or 18 → 4 to start") from None
        else:
            host.transition(uid, cfg, account, "stop")
        wait_exit(fd, 180)
    finally:
        os.close(fd)
    offline(uid, cfg, account)
    if choice == "2":
        start(uid, cfg, account, restart_check, endpoint=endpoint)
    return plan
