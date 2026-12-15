"""Read-only post-boot evidence. Never invoke a service or module action."""
import os
import subprocess
from pathlib import Path

import lifecycle as ctl
from console_ui import say as print


def processes(proc=Path("/proc")):
    users, candidates = set(), set()
    incomplete = False
    for task in proc.iterdir():
        if not task.name.isdecimal():
            continue
        try:
            name = (task / "comm").read_bytes().strip()
            if name.startswith((b"qemu-system", b"qemu-kvm", b"firecracker",
                                b"cloud-hyperviso", b"virtqemud", b"libvirtd", b"kvm")):
                candidates.add(task.name)
            for fd in (task / "fd").iterdir():
                try:
                    target = os.readlink(fd)
                except FileNotFoundError:
                    continue  # Descriptor closed during enumeration.
                if target == "/dev/kvm" or target.startswith(("anon_inode:kvm", "anon_inode:[kvm")):
                    users.add(task.name)
        except (FileNotFoundError, ProcessLookupError):
            if task.exists():
                incomplete = True
        except OSError:
            incomplete = True
    return users, candidates, incomplete


def kvm():
    modules = {line.split()[0]: line.split()[2]
               for line in Path("/proc/modules").read_text().splitlines() if line.strip()}
    for name in ("kvm", "kvm_intel", "kvm_amd"):
        print(name, "reference count", modules.get(name, "not listed"))
    flag = Path("/sys/module/kvm/parameters/enable_virt_at_load")
    print("enable_virt_at_load", flag.read_text().strip() if flag.exists() else "unknown")
    users, candidates, incomplete = processes()
    print("KVM descriptor PIDs:", *sorted(users or {"none observed"}))
    print("Potential hypervisor or manager PIDs:", *sorted(candidates or {"none observed"}))
    if Path("/proc/1/comm").read_bytes().strip() != b"systemd":
        incomplete = True
    if incomplete or not Path("/dev/kvm").is_char_device():
        print("Incomplete KVM visibility. Check host access and /dev/kvm.")
        return False
    print("Snapshot only. Review idle guests, containers and scheduled jobs separately.")
    if users or candidates:
        print("Review possible KVM consumers before any host change.")
        return False
    return True


def service(uid, owner_uid):
    unit = ctl.name(uid) + ".service"
    raw = ctl.command(ctl.CTL, "show", unit, "--no-pager",
                      "--property=User,ActiveState,Result,UnitFileState,LoadState")
    fields = dict(line.split("=", 1) for line in raw.splitlines() if "=" in line)
    print("Boot unit", fields.get("UnitFileState"), fields.get("ActiveState"), fields.get("Result"))
    ctl.require(fields.get("LoadState") == "loaded", "Boot service unavailable.")
    ctl.require(fields.get("User") == str(owner_uid), "Boot service owner mismatch.")
    journal = ctl.command("/usr/bin/journalctl", "-b", "-u", unit, "--no-pager", "-o", "cat")
    ctl.require(journal and journal != "-- No entries --", "No current boot evidence.")
    conflict = any(marker in journal for marker in (
        "VERR_VMX_IN_VMX_ROOT_MODE", "VERR_SVM_IN_USE", "VT-x is being used by another hypervisor"))
    if conflict:
        print("Hypervisor conflict recorded this boot. Check KVM use before considering changes.")
    return (fields.get("UnitFileState") == "enabled" and fields.get("ActiveState") == "active"
            and fields.get("Result") == "success" and not conflict)


def audit(uid, cfg, account):
    def probe(label, check):
        try:
            return check()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            print(label, "unverified. Check host permissions, ownership and availability.")
            return None

    def guest():
        ctl.require(cfg.stat().st_uid == account.pw_uid, "Configuration owner mismatch")
        ctl.require(Path("/dev/vboxdrv").is_char_device(), "Driver unavailable")
        state = ctl.check_state(uid, str(cfg), allow_aborted=True)["VMState"]
        print("Owner-verified VM state", state)
        return state == "running"

    visible = probe("KVM", kvm)
    active = probe("Service", lambda: service(uid, account.pw_uid))
    running = probe("Guest", guest)
    if active and running and visible:
        print("Service and guest running. Verify boot timing, SSH and application access separately.")
        return 0
    print("REVIEW REQUIRED. Do not start another instance or unload modules.")
    if not running:
        print("Use Physical host > Debian VM session diagnosis and owner recovery to compare both accounts.")
    return 2
