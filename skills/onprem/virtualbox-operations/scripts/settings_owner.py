"""Offline recovery for one private .vbox rewritten by the root session."""
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess

import automate as host
import lifecycle as ctl
import vm_power
import vm_sessions as sessions
from console_ui import ask, say
from lifecycle import require


def readable(cfg, account):
    result = subprocess.run(ctl.owner_command(account, "/usr/bin/test", "-r", str(cfg)),
                            cwd="/", capture_output=True, timeout=15)
    require(result.returncode in (0, 1) and not result.stderr, "Cannot test owner access")
    return result.returncode == 0


def describe(path):
    info = path.lstat()
    say(stat.filemode(info.st_mode), "UID", info.st_uid, "GID", info.st_gid,
        info.st_size, "bytes", repr(str(path)))


def report(cfg, account):
    say("Intended owner", ctl.command("/usr/bin/id", account.pw_name))
    describe(cfg.parent)
    for path in sorted(cfg.parent.iterdir()):
        describe(path)
    say("Configuration readable by selected owner", readable(cfg, account))


def holders(path):
    result = subprocess.run(["/usr/bin/fuser", str(path)], cwd="/", timeout=15,
                            capture_output=True, text=True)
    pids = result.stdout.split()
    say("Open file check", repr(str(path)), "| PIDs", *[p for p in pids if p.isdigit()])
    require(result.returncode == 1 and not pids and not result.stderr.strip(),
            "File busy or holder check incomplete. Keep the VM stopped.")


def preflight(uid, cfg, account):
    root = pwd.getpwuid(0)
    require(account.pw_uid != 0 and cfg.suffix == ".vbox" and cfg.resolve(strict=True) == cfg,
            "Expected a dedicated VM settings file and non-root owner")
    folder = cfg.parent.stat()
    require(folder.st_uid == account.pw_uid and not folder.st_mode & 0o022,
            "VM directory must belong to the selected owner without group or other write access")
    require(host.registry(account, direct_uuid=uid).get(uid) == cfg
            and host.registry(root, direct_uuid=uid).get(uid) == cfg,
            "Both registrations must identify the same settings file")
    actual, saved = sessions.xmlinfo(cfg)
    require(actual == uid and saved["name"], "Settings UUID or name mismatch")
    require(sessions.inventory(root, uid, cfg) == "poweroff", "Root must confirm poweroff")
    with sessions.as_account(account):
        running = ctl.command(ctl.VBOX, "list", "runningvms")
    require(not re.search(r"\{" + re.escape(uid) + r"\}", running, re.I),
            "Selected owner reports a running VM")
    unit = sessions.service(uid)
    if host.service_check(uid, account):
        require(unit.get("LoadState") == "loaded" and unit.get("ActiveState") in ("failed", "inactive")
                and unit.get("NeedDaemonReload") == "no"
                and unit.get("User") in (str(account.pw_uid), account.pw_name),
                "Service active, transitioning or inconsistent")
    else:
        require(unit.get("LoadState") == "not-found", "Unexpected service")
    active = sessions.processes(uid, saved["name"])
    disks = set(vm_power.disk_paths(uid, cfg))
    require(not active, "Guest process still present. Ownership repair blocked")
    for disk in disks:
        require(disk.stat().st_uid == account.pw_uid, "Attached VDI owner differs")
    for path in sorted(disks.union(cfg.parent.glob("*.vdi"), [cfg])):
        require(stat.S_ISREG(path.lstat().st_mode), "Expected ordinary local files")
        holders(path)
    require(not readable(cfg, account), "Settings already readable. Review ownership separately")


def pinned(fd, cfg, snapshot):
    current = os.fstat(fd)
    require(stat.S_ISREG(current.st_mode) and current.st_nlink == 1 and current.st_uid == 0
            and stat.S_IMODE(current.st_mode) == 0o600 and current.st_ctime_ns == snapshot.st_ctime_ns
            and os.path.samestat(current, snapshot) and os.path.samestat(current, cfg.lstat()), "Expected unchanged root-owned single-link mode 0600 settings")


def recover(uid, cfg, account):
    ctl.root_owner()
    fd = os.open(cfg, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        snapshot = os.fstat(fd)
        pinned(fd, cfg, snapshot)
    finally:
        os.close(fd)
    # fuser must see every holder, including our PID. Keep no descriptor
    # open during either check, then verify the reopened inode before chown.
    preflight(uid, cfg, account)
    say("Only", repr(str(cfg)), "will change to UID", account.pw_uid, "GID", account.pw_gid,
        "mode 0600. No disk edits or start.")
    token = "REPAIR " + uid
    if ask("Type " + token + " to repair ownership, Enter cancels: ") != token:
        say("Cancelled. No files changed.")
        return False
    preflight(uid, cfg, account)
    fd = os.open(cfg, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        pinned(fd, cfg, snapshot)
        os.fchown(fd, account.pw_uid, account.pw_gid)
        say("Settings ownership changed. Verifying access and offline state.")
        os.fchmod(fd, 0o600)
        info = os.fstat(fd)
        describe(cfg)
        require(os.path.samestat(info, cfg.lstat()) and info.st_uid == account.pw_uid
                and info.st_gid == account.pw_gid and stat.S_IMODE(info.st_mode) == 0o600
                and readable(cfg, account), "Ownership changed but access unverified. Repeat option 17")
        say("Configuration readable by selected owner")
    finally:
        os.close(fd)
    vm_power.offline(uid, cfg, account)
    say("Ownership repair verified. VM remains off. Use option 16 for resource changes.")
    return True
