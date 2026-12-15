"""Opt-in Debian KVM on-demand loading for the running kernel only."""
import argparse
import fcntl
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
# The isolated (-I) launcher does not place this directory on sys.path.
if __name__ == "__main__" and sys.flags.isolated:
    from runpy import run_path
    ui = run_path(str(Path(__file__).resolve().with_name("console_ui.py")))
    print, input, activity = ui["say"], ui["ask"], ui["activity"]
else:
    from console_ui import say as print, ask as input, activity

HOST, RELEASE = os.uname()[1:3]
IMAGE = Path("/boot/initrd.img-" + RELEASE)
CONF = Path("/etc/modprobe.d/virtualbox-kvm.conf")
FLAG = Path("/sys/module/kvm/parameters/enable_virt_at_load")
BODY = "# Managed by virtualbox-debian 005-kvm-fix\noptions kvm enable_virt_at_load=0\n"
BACKUPS = Path("/var/backups")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(*args):
    return subprocess.check_output(args, text=True, errors="replace",
                                   env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"})


def managed():
    require(not CONF.is_symlink(), "Refusing a configuration symlink.")
    if not CONF.exists():
        return False
    require(CONF.is_file() and CONF.read_bytes() == BODY.encode(),
            "Existing configuration differs. Review it manually.")
    return True


def options(enabled):
    lines = run("/usr/sbin/modprobe", "--showconfig").splitlines()
    values = []
    for line in lines:
        words = line.split()
        if len(words) < 2 or words[1].replace("-", "_") not in ("kvm", "kvm_intel", "kvm_amd"):
            continue
        require(words[0] not in ("blacklist", "install"), "Conflicting KVM rule.")
        if words[:2] == ["options", "kvm"]:
            values.extend(w.replace("-", "_") for w in words[2:]
                          if w.replace("-", "_").split("=")[0] == "enable_virt_at_load")
    require(values == (["enable_virt_at_load=0"] if enabled else []),
            "Unexpected effective KVM options. Check modprobe configuration.")


def inspect():
    print("Host", HOST, "kernel", RELEASE, "image", IMAGE)
    require(IMAGE.is_file() and not IMAGE.is_symlink(), "Missing or linked boot image.")
    require("enable_virt_at_load:" in run("/usr/sbin/modinfo", "-F", "parm", "kvm"),
            "KVM parameter unavailable.")
    require("kvm.enable_virt_at_load" not in Path("/proc/cmdline").read_text().replace("-", "_"),
            "Review the kernel command line override.")
    enabled = managed()
    options(enabled)
    entries = run("/usr/bin/lsinitramfs", str(IMAGE)).splitlines()
    require(entries, "Empty initramfs listing.")
    embedded = str(CONF).lstrip("/") in entries
    loaded = FLAG.read_text().strip() if FLAG.exists() else "unavailable"
    print("Managed option", enabled, "configuration in image", embedded, "live parameter", loaded)
    print("KVM module in image", any(re.search(r"/kvm\.ko(\..*)?$", e) for e in entries))
    print("Free MiB in /boot", shutil.disk_usage(IMAGE.parent).free // 2**20)
    return enabled, embedded, loaded


def verify(expected):
    enabled, embedded, _ = inspect()
    require(enabled == embedded == expected, "Configuration and boot image need review.")


def package_check():
    """Probe the same POSIX record locks used by Debian package tools."""
    for name in ("/var/lib/dpkg/lock-frontend", "/var/lib/dpkg/lock",
                 "/var/cache/apt/archives/lock", "/var/lib/apt/lists/lock"):
        if not Path(name).exists():
            continue
        fd = os.open(name, os.O_RDWR | os.O_NOFOLLOW)
        try:
            fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("Package operation in progress. Wait and retry.") from exc
        finally:
            os.close(fd)
    for task in Path("/proc").glob("[0-9]*/comm"):
        try:
            process = task.read_bytes().strip()
        except (FileNotFoundError, ProcessLookupError):
            continue
        require(process not in (b"update-initramf", b"mkinitramfs", b"depmod"),
                "Kernel maintenance in progress.")
    print("No active package locks or initramfs builders observed.")


def change(apply):
    enabled, embedded, _ = inspect()
    if enabled == embedded == apply:
        print("Already in requested state.")
        return
    require(enabled or not embedded, "Unexpected existing image configuration. Review manually.")
    size = IMAGE.stat().st_size
    require(shutil.disk_usage(IMAGE.parent).free > size * 3 and
            shutil.disk_usage(BACKUPS).free > size * 2, "Insufficient backup or rebuild space.")
    action = "APPLY" if apply else "ROLLBACK"
    print(action, CONF, "and rebuild", IMAGE, "for all users of this host.")
    print("Confirm console access, tested backup, maintenance approval and no package updates.")
    if apply:
        require(input("Tested VM restore and working recovery console confirmed? Type READY: ") == "READY",
                "Stop before boot changes. See 006-vm-backup.sh and the recovery guide.")
    token = action + " " + HOST
    require(input("Type " + token + " to continue: ") == token, "Cancelled.")
    package_check()
    folder = Path(tempfile.mkdtemp(prefix="virtualbox-kvm-", dir=BACKUPS))
    print("Private backup", folder, flush=True)
    shutil.copy2(IMAGE, folder / IMAGE.name)
    require(managed() == enabled, "Configuration changed during preview.")
    if enabled:
        shutil.copy2(CONF, folder / CONF.name)
    else:
        (folder / "configuration-absent").touch()
    changed = False
    try:
        if apply and not enabled:
            with CONF.open("x") as stream:
                changed = True
                stream.write(BODY)
            CONF.chmod(0o644)
        elif not apply:
            CONF.unlink()
            changed = True
        options(apply)
        with activity("Rebuilding and verifying initramfs"):
            run("/usr/sbin/update-initramfs", "-u", "-k", RELEASE)
            verify(apply)
    except BaseException:
        print("STOP. Do not reboot. Inspect the boot image and private backup.", file=sys.stderr)
        if changed and apply and managed():
            CONF.unlink()
        elif changed and not apply:
            with CONF.open("x") as stream:
                stream.write(BODY)
            CONF.chmod(0o644)
        raise
    print("Disk checks passed. Live module state unchanged. No reboot requested.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="preview",
                        choices=["preview", "apply", "verify", "rollback", "post-boot"])
    action = parser.parse_args().action
    if action in ("apply", "rollback"):
        require(os.geteuid() == 0, "Run in the physical host root shell.")
        change(action == "apply")
    elif action == "preview":
        inspect()
        print("Proposed option: options kvm enable_virt_at_load=0")
        print("Apply backs up the running kernel image and refreshes its initramfs.")
    elif action == "verify":
        verify(True)
    else:
        enabled, embedded, live = inspect()
        require(enabled and embedded and live in ("N", "0"), "Live setting unverified. Do not reload KVM.")
        print("On-demand mode confirmed. Check guest startup separately with 004-post-boot.sh.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError, EOFError, KeyboardInterrupt) as exc:
        print("Stopped:", str(exc), file=sys.stderr, kind="error")
        sys.exit(1)
