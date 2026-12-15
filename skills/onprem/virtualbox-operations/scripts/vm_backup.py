"""Interactive offline backup of a dedicated, local VirtualBox directory."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
import pwd
import shutil
import socket
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import automate as admin
import backup_mount
import backup_prompts as prompts
import lifecycle as ctl
import permissions
from kvm_fix import package_check
from console_ui import say as print, ask as input, activity, hash_blocks

require = ctl.require
GIB = 1024 ** 3


def device(path):
    dev = path.stat().st_dev
    return f"{os.major(dev)}:{os.minor(dev)}"


def safe_root(meta, owner):
    if meta.st_uid == 0:
        return not meta.st_mode & 0o022 or bool(meta.st_mode & stat.S_ISVTX)
    return meta.st_uid == owner and stat.S_IMODE(meta.st_mode) == 0o700


def inventory(source=None, needed=0, owner=None):
    raw = ctl.command("/usr/bin/lsblk", "-Jlb", "-o",
                      "NAME,PKNAME,TYPE,MAJ:MIN,SIZE,FSTYPE,MOUNTPOINTS")
    rows = json.loads(raw)["blockdevices"]
    disks = {r["name"] for r in rows if r["type"] == "disk"}
    parents = {r["maj:min"]: r["name"] if r["type"] == "disk" else r["pkname"]
               for r in rows if r["type"] in ("disk", "part")}
    system = parents.get(device(Path("/")))
    origin = parents.get(device(source)) if source else None
    choices = []
    print("Device | filesystem | size GiB | mount | free GiB | status")
    for row in rows:
        if row["type"] in ("loop", "rom"):
            continue
        points = row["mountpoints"] or []
        if row["type"] == "disk" and not points and not row["fstype"]:
            continue
        disk = parents.get(row["maj:min"])
        for point in points or [None]:
            free = "-"
            status = "unmounted"
            if point and point.startswith("/"):
                path = Path(point)
                try:
                    available = shutil.disk_usage(path).free
                    free = f"{available / GIB:.1f}"
                    if disk not in disks or system not in disks or (source and origin not in disks):
                        status = "unsupported disk topology"
                    elif disk == system:
                        status = "system disk"
                    elif disk == origin:
                        status = "VM disk"
                    elif row["fstype"] not in ("ext4", "xfs"):
                        status = "requires ext4 or XFS"
                    elif not path.is_mount() or device(path) != row["maj:min"] or path.resolve() != path:
                        status = "mount mismatch"
                    elif os.statvfs(path).f_flag & os.ST_RDONLY:
                        status = "read-only"
                    elif source is not None and not safe_root(path.stat(), owner):
                        status = "requires root control or private VM owner mount"
                    elif available < needed:
                        status = "insufficient space"
                    elif source is None:
                        status = "check against selected VM"
                    else:
                        choices.append((path, row["maj:min"], row["name"]))
                        status = f"eligible #{len(choices)}"
                except OSError:
                    status = "unavailable"
            print(f"/dev/{row['name']} | {row['fstype'] or '-'} | {row['size']/GIB:.1f} | "
                  f"{ascii(point) if point else '-'} | {free} | {status}",
                  kind="backup" if status.startswith("eligible #") else None)
    return choices


@activity("Checking disk layout and capacity")
def layout(cfg, uid, data, account):
    disks = permissions.local_disks(cfg, uid, data)
    machine = ET.parse(cfg).find("{*}Machine")
    require(machine.find(".//{*}Snapshot") is None and not machine.get("currentSnapshot"),
            "Snapshot chain detected. Use a snapshot-aware backup.")
    require(len(machine.findall(".//{*}HardDisk")) == len(disks),
            "Unattached or additional media registered. Review storage.")
    for node in machine.iter():
        tag = node.tag.split("}")[-1]
        if tag in ("NVRAM", "TPM", "TrustedPlatformModule"):
            for key in ("path", "location", "file"):
                if node.get(key):
                    item = (cfg.parent / node.get(key)).resolve()
                    require(item.is_relative_to(cfg.parent) and item.is_file(), "External firmware state.")
    require(cfg.parent.stat().st_uid == account.pw_uid and not cfg.parent.stat().st_mode & 0o022,
            "Use a dedicated owner-controlled VM folder.")
    require(all(path.is_file() for path in disks), "Missing local disk.")
    size = 0
    def fail(error):
        raise error
    source_dev = cfg.stat().st_dev
    for root, dirs, files in os.walk(cfg.parent, onerror=fail):
        for name in dirs + files:
            path = Path(root) / name
            info = path.lstat()
            require(info.st_uid == account.pw_uid and info.st_dev == source_dev
                    and not path.is_mount() and (stat.S_ISDIR(info.st_mode) or
                    (stat.S_ISREG(info.st_mode) and info.st_nlink == 1)),
                    "Unexpected owner, linked file, mount or special file in VM directory.")
            require(path.suffix.lower() != ".vbox" or path == cfg, "Multiple VMs in folder.")
            require(path.suffix.lower() != ".vdi" or path in disks, "Unaccounted VDI.")
            size += info.st_size + 4096
    return size + max(GIB, size // 20)


def private(path):
    path.mkdir(mode=0o700, exist_ok=True)
    meta = path.lstat()
    require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == os.geteuid()
            and not meta.st_mode & 0o077 and not path.is_mount(), "Unsafe backup folder.")
    return path


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in hash_blocks(stream):
            value.update(block)
    return value.hexdigest()


def verify(folder):
    archive = folder / "vm.tar"
    require(not folder.name.endswith(".partial") and archive.is_file() and not archive.is_symlink(),
            "Incomplete or missing archive.")
    expected = (folder / "SHA256SUMS").read_text()
    require(expected == digest(archive) + "  vm.tar\n", "Archive checksum mismatch.")
    print("SHA-256 verified", archive)


@contextmanager
def vault(parent):
    path = private(parent / "VirtualBox-Backups")
    fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        pinned = Path("/proc/self/fd") / str(fd)
        info = os.fstat(fd)
        require(info.st_uid == os.geteuid() and not info.st_mode & 0o077
                and info.st_dev == parent.stat().st_dev and path.samefile(pinned),
                "Unsafe or replaced backup parent.")
        yield pinned
        require(not path.is_symlink() and path.samefile(pinned), "Backup parent moved. Review disk.")
    finally:
        os.close(fd)


def archive(parent, cfg, uid, account, offline):
    with vault(parent) as pinned:
        result = write_archive(pinned, cfg, uid, account, offline)
        return parent / "VirtualBox-Backups" / result.relative_to(pinned)


def write_archive(parent, cfg, uid, account, offline):
    target = private(parent / uid)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%S.%fZ")
    work = target / (stamp + ".partial")
    work.mkdir(mode=0o700)
    path = work / "vm.tar"
    print("Writing", path.resolve(), flush=True)
    tar = ctl.owner_command(account, "/usr/bin/tar", "-C", str(cfg.parent))
    with activity("Writing offline VM archive"), path.open("xb") as out:
        subprocess.run((*tar, "--create", "--sparse", "--one-file-system", "-f", "-", "."),
                       stdout=out, check=True)
        os.fsync(out.fileno())
    print("Comparing archive against the powered-off source", flush=True)
    with activity("Comparing archive with offline VM"), path.open("rb") as stream:
        subprocess.run((*tar, "--compare", "-f", "-"), stdin=stream, check=True)
    offline()
    checksum = digest(path)
    with (work / "SHA256SUMS").open("x") as stream:
        stream.write(checksum + "  vm.tar\n")
        stream.flush()
        os.fsync(stream.fileno())
    final = target / stamp
    require(not final.exists(), "Backup timestamp collision.")
    work.rename(final)
    for directory in (final, target, target.parent, parent):
        fd = os.open(directory, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    print("Compared and recorded SHA-256", checksum)
    return final


def backup(create, guided=False):
    ctl.root_owner()
    host = socket.gethostname()
    print("Physical host", host)
    require(prompts.confirm(f"Confirm physical hostname (type {host}, Enter cancels): ", host), "Cancelled")
    while True:
        login = input("VM owner's Linux login (Enter cancels): ").strip()
        require(login, "Cancelled")
        try:
            account = pwd.getpwnam(login)
            break
        except KeyError:
            print("Unknown Linux account. Enter the host login of the registered VM owner.")
    ctl.owner = account
    entries = list(admin.registry(account).items())
    uid, cfg = entries[prompts.choose("Select VM number", [f"{u} {p}" for u, p in entries])]
    require(admin.registry(pwd.getpwuid(0)).get(uid, cfg) == cfg, "Conflicting root registration.")
    data = admin.check_config(uid, cfg, account)
    result = backup_selected(uid, cfg, account, data, create, guided)
    if result is None:
        return
    completed, dev = result
    running = data["VMState"] == "running"
    if running and prompts.confirm("Type START to restore guest service now, Enter to leave it off: ", "START"):
        admin.transition(uid, cfg, account, "start")
    else:
        print("Guest left powered off.")
    if guided and prompts.confirm("Type VERIFY to recheck SHA-256 now: ", "VERIFY"):
        verify(completed)
    if guided:
        backup_mount.detach(dev, "rw")


def backup_selected(uid, cfg, account, data, create, guided, before_stop=None):
    """Back up the selected registration and leave the guest off for the caller."""
    running = data["VMState"] == "running"
    require(running or data["VMState"] == "poweroff", "Guest must be running or powered off.")
    needed = layout(cfg, uid, data, account)
    print(f"Required including reserve {needed/GIB:.2f} GiB")
    choice = None
    if guided:
        inventory(cfg, needed, account.pw_uid)
        print("VM memory (MiB)", data.get("memory", "unknown"))
        unit = admin.service_check(uid, account)
        if unit:
            print(ctl.command(ctl.CTL, "show", unit.name, "-p", "ActiveState", "-p", "Result",
                              "-p", "SubState", "-p", "UnitFileState"))
        choice = backup_mount.guide(cfg, lambda items: prompts.choose("Select backup partition number", items))
        if choice is None:
            inventory(cfg, needed, account.pw_uid)
            return
    choices = inventory(cfg, needed, account.pw_uid)
    require(choices, "No eligible mounted disk. Check host mounts. Nothing stopped.")
    package_check()
    if guided:
        require(choice in choices, "Selected mount is ineligible. No shutdown.")
        if not prompts.confirm("Type BACKUP to continue to shutdown planning, Enter to finish: ", "BACKUP"):
            backup_mount.detach(choice[1], "rw")
            return
    else:
        if not create:
            return
        choice = choices[prompts.number("Eligible destination number", len(choices))]
    mount, dev, name = choice
    admin.service_check(uid, account)
    print("Full dedicated folder", cfg.parent, "to", mount, "on /dev/" + name)
    print("External ISOs, shared folders and host services are outside this backup.")
    if running:
        print("A failed copy may leave the VM off. Check the owner and service before recovery.")
        print("Guest downtime includes shutdown, copy, comparison and hashing. Restart is separate.")
    token = ("STOP AND BACK UP " if running else "BACK UP ") + uid
    require(prompts.confirm("Confirm maintenance window and recovery access. Type " + token + ": ", token),
            "Cancelled.")
    def offline():
        require(ctl.check_state(uid, str(cfg))["VMState"] == "poweroff", "VM is no longer off.")
        admin.disk_check(cfg, account)

    fd = os.open(mount, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        pinned = Path("/proc/self/fd") / str(fd)
        if guided:
            require(backup_mount.mode(dev) == "rw", "Backup disk changed.")
        require(device(pinned) == dev and choice in inventory(cfg, needed, account.pw_uid), "Destination changed.")
        require(safe_root(pinned.stat(), account.pw_uid), "Mount ownership changed.")
        with vault(pinned) as directory:
            private(directory / uid)
            require(ctl.check_state(uid, str(cfg))["VMState"] == data["VMState"], "Guest state changed.")
            if before_stop:
                before_stop()
            if running:
                admin.transition(uid, cfg, account, "stop")
            offline()
            current = admin.check_config(uid, cfg, account)
            require(choice in inventory(cfg, layout(cfg, uid, current, account), account.pw_uid),
                    "Recheck storage.")
            final = write_archive(directory, cfg, uid, account, offline)
            require(device(mount) == dev and mount.is_mount(), "Backup disk disconnected.")
            completed = mount / "VirtualBox-Backups" / final.relative_to(directory)
        os.fsync(fd)
        print("Backup folder", completed)
    finally:
        os.close(fd)
    return completed, dev


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("disks", "preview", "create", "verify", "guide"), nargs="?", default="disks")
    parser.add_argument("folder", nargs="?", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    prompts.enable_editing()
    if args.action == "guide":
        if prompts.confirm("Type TEST to run the local test suite first, Enter to skip: ", "TEST"):
            with activity("Running backup self-tests"):
                result = subprocess.run([sys.executable, "-B", "-E", "-s", "-m", "unittest", "discover",
                                         "-s", str(Path(__file__).parent)], stdout=subprocess.DEVNULL,
                                        stderr=subprocess.PIPE, text=True)
            print(result.stderr if result.returncode else "\n".join(result.stderr.splitlines()[-3:]))
            result.check_returncode()
        backup(False, guided=True)
    elif args.action == "verify":
        require(args.folder, "Supply the completed timestamp folder.")
        verify(args.folder)
    elif args.action == "disks":
        inventory()
    else:
        backup(args.action == "create")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, ET.ParseError,
            EOFError, KeyboardInterrupt) as exc:
        print(f"Stopped: {exc}. Check guest state. Partial folders are not backups.", file=sys.stderr, kind="error")
        sys.exit(1)
