"""Sent over authenticated SSH. Never partition or format guest devices."""
import fcntl
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def edit(text, fs, target, add):
    entry = f"UUID={fs} {target} ext4 defaults,nofail 0 2 # vbox-data-{fs}"
    lines = text.splitlines(keepends=True)
    for line in lines:
        fields = line.split("#", 1)[0].split()
        if len(fields) >= 2 and (fs in fields[0] or fields[1] == target):
            check(line.rstrip("\n") == entry, "Conflicting fstab entry")
    clean = "".join(line for line in lines if line.rstrip("\n") != entry)
    if not add:
        return clean
    return clean + ("\n" if clean and not clean.endswith("\n") else "") + entry + "\n"


def replace(path, old, new):
    check(path.read_text() == old, "fstab changed concurrently")
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as out:
        out.write(new)
        out.flush()
        os.fsync(out.fileno())
    shutil.copystat(path, out.name)
    os.replace(out.name, path)


def main(op, machine, fs, name):
    os.environ["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin"
    check(os.geteuid() == 0, "Guest administrator required")
    actual = uuid.UUID(Path("/sys/class/dmi/id/product_uuid").read_text().strip())
    check(uuid.UUID(machine) in (actual, uuid.UUID(bytes_le=actual.bytes)), "Wrong guest UUID")
    check(op in ("probe", "mount", "remove") and str(uuid.UUID(fs)) == fs, "Invalid operation")
    check(re.fullmatch("[a-z][a-z0-9_-]{0,31}", name), "Invalid volume name")
    target = "/mnt/" + name
    point = Path(target)
    table = Path("/etc/fstab")
    check(table.is_file() and not table.is_symlink(), "Expected regular fstab")
    check(point.resolve() == point and not point.is_symlink(), "Unsafe mount path")
    check(all(shutil.which(x) for x in ("findmnt", "mount", "umount", "blkid")), "Missing util-linux")
    lock = open("/run/vbox-volume.lock", "a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    old = table.read_text()
    new = edit(old, fs, target, op != "remove")
    mounted = os.path.ismount(target)
    if mounted:
        check(run("findmnt", "-rn", "-M", target, "-o", "UUID") == fs, "Different mount")
    elif point.exists():
        check(point.is_dir() and not any(point.iterdir()), "Mount point in use")
    if op == "probe":
        return
    device = run("blkid", "-c", "/dev/null", "-t", "UUID=" + fs, "-o", "device")
    check(device.startswith("/dev/") and "\n" not in device, "Expected one device")
    check(run("blkid", "-s", "TYPE", "-o", "value", device) == "ext4", "Unexpected filesystem")
    mounts = subprocess.run(["findmnt", "-rn", "-S", device, "-o", "TARGET"],
                            capture_output=True, text=True)
    check((mounted and mounts.returncode == 0 and mounts.stdout.strip() == target)
          or (not mounted and mounts.returncode == 1 and not mounts.stderr),
          "Volume has an unexpected mount")
    if op == "remove":
        if mounted:
            run("umount", target)
        check(not os.path.ismount(target), "Still mounted")
        replace(table, old, new)
    else:
        point.mkdir(exist_ok=True)
        if not mounted:
            run("mount", "-t", "ext4", device, target)
        check(run("findmnt", "-rn", "-M", target, "-o", "UUID") == fs, "Mount mismatch")
        replace(table, old, new)
    if Path("/run/systemd/system").exists():
        run("systemctl", "daemon-reload")
    print(op, target, fs, "verified")


if __name__ == "__main__":
    main(*sys.argv[1:])
