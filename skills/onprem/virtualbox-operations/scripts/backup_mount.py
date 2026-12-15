"""Guided inspection of an existing ext4 partition on a separate disk."""
import json
import os
import re
import shutil
import stat
import subprocess
import uuid
from pathlib import Path

import lifecycle as ctl
from backup_prompts import confirm
from console_ui import say as print, activity

require = ctl.require
TARGET = Path("/mnt/vm-backups")
SECURITY = {"nodev", "nosuid", "noexec"}


def dev(path):
    number = path.stat().st_dev
    return f"{os.major(number)}:{os.minor(number)}"


def candidates(cfg):
    rows = json.loads(ctl.command("/usr/bin/lsblk", "-Jlb", "-o",
                      "NAME,PKNAME,TYPE,MAJ:MIN,SIZE,FSTYPE,UUID,MOUNTPOINTS"))["blockdevices"]
    disks = {r["name"] for r in rows if r["type"] == "disk"}
    parents = {r["maj:min"]: r["name"] if r["type"] == "disk" else r["pkname"]
               for r in rows if r["type"] in ("part", "disk")}
    excluded = {parents.get(dev(path)) for path in (Path("/"), cfg, Path("/boot"))}
    require(excluded <= disks, "Cannot identify physical system and VM disks.")
    result = []
    for row in rows:
        if (row["type"] != "part" or row["fstype"] != "ext4" or not row["uuid"]
                or row["pkname"] not in disks - excluded):
            continue
        key = str(uuid.UUID(row["uuid"]))
        if sum(r["uuid"] == key for r in rows) != 1:
            continue
        mounts = tuple(m for m in row["mountpoints"] or [] if m)
        if mounts in ((), (str(TARGET),)):
            result.append((key, row["maj:min"], row["name"], mounts))
    return result


def identity(cfg, selection):
    require(selection in candidates(cfg), "Disk identity or mounts changed. Run the guide again.")
    key, number, _, _ = selection
    source = Path("/dev/disk/by-uuid") / key
    meta = source.stat()
    require(stat.S_ISBLK(meta.st_mode) and
            f"{os.major(meta.st_rdev)}:{os.minor(meta.st_rdev)}" == number, "UUID mismatch.")
    return source


def mode(number):
    rows = json.loads(ctl.command("/usr/bin/findmnt", "-J", "-M", str(TARGET),
                                  "-o", "TARGET,MAJ:MIN,FSROOT,FSTYPE,OPTIONS"))["filesystems"]
    require(len(rows) == 1, "Ambiguous mount.")
    row = rows[0]
    require(row["target"] == str(TARGET) and row["maj:min"] == number and row["fsroot"] == "/"
            and row["fstype"] == "ext4" and TARGET.resolve() == TARGET and dev(TARGET) == number,
            "Unexpected mount or filesystem.")
    flags = set(row["options"].split(","))
    print(TARGET, row["fstype"], row["options"])
    require(SECURITY <= flags, "Expected nodev,nosuid,noexec.")
    if "ro" in flags:
        require(flags & {"noload", "norecovery"}, "Expected read-only inspection without replay.")
        return "ro"
    require("rw" in flags and not flags & {"noload", "norecovery"}, "Unsafe writable mount.")
    return "rw"


def attach(source, number, writable):
    require(TARGET.parent.resolve() == TARGET.parent and TARGET.parent.stat().st_uid == 0
            and not TARGET.parent.stat().st_mode & 0o022, "Unsafe mount parent.")
    TARGET.mkdir(mode=0o700, exist_ok=True)
    meta = TARGET.lstat()
    require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == 0 and not meta.st_mode & 0o022
            and not TARGET.is_mount() and not any(TARGET.iterdir()), "Mount point busy or unsafe.")
    options = ("rw" if writable else "ro,noload") + ",nodev,nosuid,noexec"
    ctl.command("/usr/bin/mount", "-t", "ext4", "-o", options, str(source), str(TARGET), timeout=120)
    require(mode(number) == ("rw" if writable else "ro"), "Unexpected mount mode.")


@activity("Inspecting backup storage")
def inspect(cfg):
    total, used, free = shutil.disk_usage(TARGET)
    print(f"Filesystem GiB: {total/2**30:.1f} total, {used/2**30:.1f} used, {free/2**30:.1f} available")
    print("Top-level contents including hidden entries. Keep this list private.")
    for path in sorted(TARGET.iterdir()):
        info = path.lstat()
        print(stat.filemode(info.st_mode), info.st_uid, info.st_gid, info.st_size, ascii(path.name))
    for path, depth in ((TARGET, "--max-depth=1"), (cfg.parent, "--summarize")):
        output = subprocess.check_output(["/usr/bin/du", "-x", "-h", "-0", depth, "--", str(path)],
                                         timeout=900)
        for line in output.split(b"\0"):
            if line:
                size, name = line.split(b"\t", 1)
                print(size.decode(), ascii(os.fsdecode(name)))


def clean(source):
    details = subprocess.check_output(["/usr/sbin/tune2fs", "-l", str(source)],
                                      env={"LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin"}, text=True)
    require(re.search(r"^Filesystem state:\s+clean$", details, re.M), "Check filesystem health first.")


def detach(number, state):
    if not confirm("Type DETACH to unmount this backup disk, Enter to keep it mounted: ", "DETACH"):
        return False
    require(mode(number) == state, "Mount changed.")
    ctl.command("/usr/bin/umount", str(TARGET), timeout=120)
    print("Backup mount detached.")
    return True


def check_fstab(key, name, source):
    for line in Path("/etc/fstab").read_text().splitlines():
        fields = line.split("#", 1)[0].split()
        if len(fields) > 1 and (fields[1] == str(TARGET) or
                                fields[0] in (str(source), "UUID=" + key, "/dev/" + name)):
            require(fields[1] == str(TARGET) and fields[0] in
                    (str(source), "UUID=" + key, "/dev/" + name), "Conflicting fstab entry.")
            print("Matching fstab entry already exists. It will remain unchanged.")


def guide(cfg, select):
    items = candidates(cfg)
    require(items, "No separate ext4 partition available at the guided mount point or unmounted.")
    selected = items[select([f"/dev/{name} UUID={key} {mounts or 'unmounted'}"
                             for key, _, name, mounts in items])]
    key, number, name, mounts = selected
    source = identity(cfg, selected)
    print("Selected", source, "at", TARGET)
    check_fstab(key, name, source)
    if not mounts:
        clean(source)
        require(confirm(f"Type INSPECT {name} to create the mount point and mount read-only: ",
                        "INSPECT " + name), "Cancelled.")
        attach(identity(cfg, selected), number, False)
    state = mode(number)
    inspect(cfg)
    if state == "ro" and detach(number, state):
        return None
    mounted = (key, number, name, (str(TARGET),))
    if state == "ro":
        print("Enter keeps the inspection mount read-only. WRITE detaches it and mounts normally.")
        print("A writable mount may replay the journal. Close any files on this disk first.")
        if not confirm(f"Type WRITE {name} to allow writes on this disk: ", "WRITE " + name):
            print("Inspection complete. Disk remains read-only.")
            return None
        identity(cfg, mounted)
        require(mode(number) == "ro", "Mount changed.")
        ctl.command("/usr/bin/umount", str(TARGET), timeout=120)
        try:
            detached = (key, number, name, ())
            clean(identity(cfg, detached))
            attach(identity(cfg, detached), number, True)
        except BaseException:
            print("Writable transition failed. Check the current mount before retrying.")
            raise
    identity(cfg, mounted)
    require(mode(number) == "rw", "Writable mode not verified.")
    return TARGET, number, name
