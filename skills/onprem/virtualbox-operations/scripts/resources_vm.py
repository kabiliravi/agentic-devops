"""Debian owner-aware offline changes with verified guest data volumes."""
import fcntl
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import subprocess
import sys
import time
import uuid
import xml.etree.ElementTree as ET

import automate as host
import lifecycle as ctl
import post_boot
import vm_backup
import settings_owner
import vm_sessions
import vm_power
from lifecycle import require
from vbox_repair import select
import navigation as nav
import prompt_defaults as hints
from console_ui import say as print, ask as input, activity, section


def choose(items):
    items = list(items)
    return items[select(items, "resources")]


def number(label, low, high, parent=None):
    prompt = f"{label} ({low}..{high}): "
    value = int(nav.read(prompt, parent) if parent else input(prompt))
    require(low <= value <= high, "Outside supported range")
    return value


def vbox(*args):
    return ctl.command(ctl.VBOX, *map(str, args), timeout=3600)


def cpu_limit():
    return min(len(os.sched_getaffinity(0)), 32)


def restart_check():
    if not Path("/sys/module/kvm").exists():
        return
    flag = Path("/sys/module/kvm/parameters/enable_virt_at_load")
    require(flag.is_file() and flag.read_text().strip() in ("N", "0"),
            "KVM may reserve hardware virtualization. Review the host KVM menu before shutdown.")
    users, _, incomplete = post_boot.processes()
    require(not users and not incomplete, "Active or unverified KVM use. Review before shutdown.")


def preflight(uid, cfg, account, data, plan):
    running = data["VMState"] == "running"
    if isinstance(plan, dict) and "cpus" in plan:
        count = int(plan["cpus"])
        limit = cpu_limit()
        require(1 <= count <= limit, "Requested CPU count exceeds the available range")
        require(count == 1 or data.get("ioapic") == "on", "Multiple CPUs require I/O APIC")
        require(data.get("cpuhotplug", "off") == "off", "CPU hot-plug configuration needs review")
        print(f"CPU check PASS | current {data['cpus']} | requested {count} | host limit {limit}")
    unit = host.service_check(uid, account)
    if unit:
        state = ctl.command(ctl.CTL, "show", "-p", "ActiveState", "--value", unit.name)
        require(state in ("active", "inactive", "failed") and (running or state != "active"),
                "Boot service is transitioning or stale. Review the post-boot audit.")
        require(ctl.paths(uid)[1].is_file(), "Boot service helper missing")
    if running:
        require(data.get("acpi") == "on", "ACPI disabled or unverified. Cannot request graceful shutdown.")
        restart_check()
    host.disk_check(cfg, account, running=running)
    print("Resource preflight PASS. Backup and recovery access require operator confirmation.")


@activity("Reading virtual disk size")
def medium_sizes(identifier):
    """Read only the size fields, never print potentially sensitive medium properties."""
    try:
        info = ctl.command(ctl.VBOX, "showmediuminfo", "disk", str(uuid.UUID(identifier)), timeout=15)
    except (ValueError, OSError, subprocess.SubprocessError):
        return "unknown", "unknown"

    def field(label):
        match = re.search(r"^" + label + r":[ \t]+([0-9.]+[ \t]+[A-Za-z]+)", info, re.M)
        return match[1] if match else "unknown"

    return field("Capacity"), field("Size on disk")


def preview(uid, cfg, data):
    print("\n=== Current VM specifications (read-only) ===")
    print("VM", data.get("name", cfg.stem), "| UUID", uid, "| state", data["VMState"])
    print("Configured guest OS", data.get("ostype", "unknown"))
    print(f"vCPUs {data['cpus']} | RAM {data['memory']} MiB ({int(data['memory']) / 1024:g} GiB)")
    print("Attached hard disks (host allocation differs from free space inside the guest)")
    controllers = ET.parse(cfg).findall("{*}Machine/{*}Hardware//{*}StorageController")
    count = 0
    for ctrl in controllers:
        name = ctrl.attrib["name"]
        for dev in ctrl.findall("{*}AttachedDevice[@type='HardDisk']"):
            count += 1
            slot = dev.attrib["port"] + "-" + dev.get("device", "0")
            image = dev.find("{*}Image")
            saved = image.get("uuid", "").strip("{}").lower() if image is not None else ""
            live = data.get(f'"{name}-ImageUUID-{slot}"', "").strip("{}").lower()
            require(not (live and saved and live != saved), "Live disk differs from saved attachment")
            capacity, used = medium_sizes(live or saved)
            path = data.get(f'"{name}-{slot}"', live or saved or "unknown")
            print(f"  Disk {count} | {name} port/device {slot} | capacity {capacity} | size on host {used}")
            print("   ", path)
    if not count:
        print("  No hard disks listed in saved configuration")
    print("Enabled network adapters")
    slots = [k[3:] for k in sorted(data) if re.fullmatch("nic[1-8]", k) and data[k] != "none"]
    for slot in slots:
        mode = data["nic"+slot]
        bridge = data.get("bridgeadapter"+slot, "unknown") if mode == "bridged" else ""
        print("  Slot", slot, "|", data.get("nictype"+slot, "unknown"), "|", mode, bridge,
              "| cable", data.get("cableconnected"+slot, "unknown"))
    if not slots:
        print("  None enabled")
    print("=== End of preview ===\n")


BACK_TO_RESOURCES = object()


def settings(data):
    options = ["vCPUs", "RAM (MiB)", "Network adapter model", "Network attachment",
               "Add data disk", "Unmount and detach data disk", "Reattach and mount data disk",
               "Repair persistent mount", "Undo last CPU, RAM or network change"]
    nav.location("Physical host", "16 Resources", data.get("name", "Selected VM"))
    print("Which resource do you want to change?")
    icons = "🔧 🧠 🌐 🔗 ➕ 📤 📥 🛠️ ↩️".split()
    for index, label in enumerate(options, 1):
        if index == 5:
            section("Guest storage", "backup")
        elif index == 9:
            section("Recovery and exit", "info")
        print(index, label, icon=icons[index - 1])
    print("0 Return to host menu without changes", icon="🔙")
    choice = number("Choose operation", 0, len(options), "physical host")
    if not choice:
        return None
    action = options[choice-1]
    nav.location("Physical host", "16 Resources", action)
    try:
        return resource_value(data, action)
    except nav.Jump as jump:
        if jump.code != nav.PARENT:
            raise
        return BACK_TO_RESOURCES


def resource_value(data, action):
    if action == "vCPUs":
        return {"cpus": str(number("New total vCPUs", 1, cpu_limit(), "resources"))}
    if action == "RAM (MiB)":
        limit = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 1048576
        return {"memory": str(number(action, 128, limit - 1024, "resources"))}
    if action.startswith("Network"):
        slot = choose(sorted(k[3:] for k in data if re.fullmatch("nic[1-8]", k)
                             and data[k] in ("nat", "bridged")))
        if action.endswith("model"):
            return {"nictype"+slot: choose(["virtio", "82540EM", "82543GC", "82545EM", "Am79C973"])}
        mode = choose(["nat", "bridged"])
        result = {"nic"+slot: mode}
        if mode == "bridged":
            result["bridgeadapter"+slot] = choose(re.findall(r"^Name:\s+(.+)$", vbox("list", "bridgedifs"), re.M))
        return result
    return action.split()[0]


def verify(data, changes):
    for key, value in changes.items():
        require(data.get(key) == value, "Verification failed for "+key)


def modify(uid, changes):
    args = []
    for key, value in changes.items():
        option = key.replace("nictype", "nic-type").replace("bridgeadapter", "bridge-adapter")
        args.extend(["--"+option, value])
    vbox("modifyvm", uid, *args)


def sata(cfg):
    hw = ET.parse(cfg).find("{*}Machine/{*}Hardware")
    controllers = hw.findall(".//{*}StorageController[@type='AHCI']")
    require(len(controllers) == 1, "Expected one SATA controller")
    ctrl = controllers[0]
    used = {int(dev.attrib["port"]) for dev in ctrl.findall("{*}AttachedDevice")}
    return ctrl.attrib["name"], int(ctrl.attrib["PortCount"]), used


def port_for(used):
    require(0 in used, "Expected system disk on SATA port 0")
    return next((p for p in range(1, 30) if p not in used), None)


def guest(endpoint, op, volume, wait=False):
    script = Path(__file__).with_name("guest_volume.py").read_text()
    args = ["/usr/bin/ssh", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
            "-oConnectTimeout=5", endpoint, "sudo -n /usr/bin/python3 -I -",
            op, volume["machine"], volume["fs"], volume["name"]]
    deadline = time.monotonic() + 180
    while True:
        with activity("Connecting to guest over SSH"):
            result = subprocess.run(args, input=script, text=True, timeout=90)
        if result.returncode == 0:
            return
        require(wait and result.returncode == 255 and time.monotonic() < deadline,
                "Guest operation failed. Check trusted SSH, sudo, guest identity and mount state.")
        time.sleep(4)


@activity("Preparing ext4 disk and converting to VDI")
def create(account, disk, vol):
    work = disk.with_suffix(".work")
    raw = str(work/"new.raw")
    def owned(*args):
        ctl.command(*ctl.owner_command(account, *args), timeout=3600)
    require(not os.path.lexists(disk), "Disk exists")
    owned("/usr/bin/mkdir", "-m", "700", str(work))
    owned("/usr/bin/truncate", "-s", str(vol["gib"])+"G", raw)
    try:
        owned("/usr/sbin/mkfs.ext4", "-q", "-U", vol["fs"], raw)
        vbox("convertfromraw", raw, disk, "--format", "VDI", "--uuid", vol["medium"])
    finally:
        owned("/usr/bin/rm", "-f", "--", raw)
        owned("/usr/bin/rmdir", str(work))
    owned("/usr/bin/chmod", "600", str(disk))


def parked(disk):
    return disk.with_suffix(".vdi.offline")


def move(account, source, target):
    require(source.is_file() and not source.is_symlink() and not os.path.lexists(target),
            "Expected a single managed disk")
    ctl.command(*ctl.owner_command(account, "/usr/bin/mv", "-n", "--", str(source), str(target)))
    require(target.is_file() and not source.exists(), "Disk rename failed")


def attached(data, ctrl, port):
    return data.get(f'"{ctrl}-ImageUUID-{port}-0"', "").strip("{}").lower()


def volume_plan(action, folder, cfg, data, uid):
    machine = ET.parse(cfg).find("{*}Machine")
    require(machine is not None and machine.find(".//{*}Snapshot") is None
            and not machine.get("currentSnapshot"), "Snapshot chains unsupported")
    ctrl, count, used = sata(cfg)
    if action == "Add":
        name = input("New mount name under /mnt: ").strip()
        require(re.fullmatch("[a-z][a-z0-9_-]{0,31}", name), "Use lowercase letters, digits, _ or -")
        require(not (folder/(name+".json")).exists(), "Volume already recorded")
        size = number("Disk GiB", 1, max(0, shutil.disk_usage(cfg.parent).free // 2**30 - 2), "resources")
        vol = dict(name=name, fs=str(uuid.uuid4()), medium=str(uuid.uuid4()), gib=size,
                   machine=str(uuid.UUID(data.get("hardwareuuid", uid).strip("{}"))))
    else:
        name = choose(sorted(p.stem for p in folder.glob("*.json")))
        vol = json.loads((folder/(name+".json")).read_text())
    disk = cfg.parent / ("data-"+vol["fs"]+".vdi")
    if action in ("Unmount", "Repair"):
        ports = [p for p in used if p and attached(data, ctrl, p) == vol["medium"]]
        require(len(ports) == 1, "Managed data disk not attached or snapshot active")
        port = ports[0]
        require(data.get(f'"{ctrl}-{port}-0"') == str(disk), "Disk path mismatch")
    else:
        port = port_for(used)
        require(port is not None, "SATA controller full")
        if action == "Reattach":
            require((disk.is_file() != parked(disk).is_file()) and vol["medium"] not in str(data),
                    "Missing, ambiguous or attached VDI")
            source = disk if disk.exists() else parked(disk)
            require(not source.is_symlink(), "Linked VDI")
            with source.open("rb") as stream:
                stream.seek(392)
                require(str(uuid.UUID(bytes_le=stream.read(16))) == vol["medium"], "VDI identity mismatch")
    print(action, disk, vol["gib"], "GiB", ctrl, port, "/mnt/"+name)
    return vol, disk, ctrl, count, port


def attach(uid, ctrl, count, port, disk):
    if disk and port >= count:
        vbox("storagectl", uid, "--name", ctrl, "--portcount", port+1)
    vbox("storageattach", uid, "--storagectl", ctrl, "--port", port,
         "--device", 0, "--type", "hdd", "--medium", disk or "none")


def ask_backup(parent=None):
    section("Backup decision", "backup")
    print("A full offline backup includes the VM directory and local disks. It extends downtime.")
    print("NO skips a new archive. Use it only with a tested backup. A settings copy excludes disk data.")
    while True:
        prompt = "Create a full VM backup before this change? [yes/no, Enter cancels] "
        reply = (nav.read(prompt, parent) if parent else input(prompt)).strip().lower()
        if not reply:
            raise ValueError("Cancelled before shutdown")
        if reply in ("yes", "y", "no", "n"):
            if reply in ("no", "n"):
                return False
            missing = [name for name in ("lsblk", "findmnt", "mount", "umount", "tune2fs", "tar", "du")
                       if not shutil.which(name)]
            require(not missing, "Missing backup tools. Use T in the launcher: " + ", ".join(missing))
            return True
        print("Enter yes or no, or press Enter to cancel.")


def full_backup(uid, cfg, account, data, before_stop):
    result = vm_backup.backup_selected(uid, cfg, account, data, True, True, before_stop)
    require(result is not None, "Backup cancelled. Resource change cancelled.")
    completed, dev = result
    vm_backup.verify(completed)
    vm_backup.backup_mount.detach(dev, "rw")
    print("Full backup verified", completed)


def main(base=Path("/root/.vbox-resources"), selected=None, sessions=False, power=False):
    from backup_prompts import enable_editing
    enable_editing()
    require(os.geteuid() == 0, "Run on Debian as administrator")
    os.umask(0o077)
    hostname = socket.gethostname()
    hints.confirm_host()
    account = hints.owner(host.registry)
    ctl.owner = account
    registry = host.registry(account)
    if selected:
        require(selected in registry, "Inspected VM is not registered under this owner")
        uid = selected
    else:
        print("Select the VM by its UUID and settings file")
        uid = list(registry)[select([f"{uid}  {path}" for uid, path in registry.items()], "physical host",
                                    hints.vm_index(registry, account.pw_name))]
    hints.selected(uid, account.pw_name)
    cfg = registry[uid]
    ctl.name(uid)
    folder = base / uid
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = open(folder/"lock", "a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if sessions:
        ctl.root_owner()
        settings_owner.report(cfg, account)
        if account.pw_uid and cfg.lstat().st_uid == 0:
            settings_owner.recover(uid, cfg, account)
            return
    cpu_trial = None
    if power:
        cpu_trial = vm_power.run(uid, cfg, account, folder, restart_check, cpu_limit, ask_backup, preview)
        if cpu_trial is None:
            return
    evidence = vm_sessions.audit(uid, cfg, account, details=sessions)
    if cpu_trial:
        require(evidence == ("poweroff", None), "Power state changed after shutdown")
    if evidence[0] == "handoff":
        vm_sessions.recover(uid, cfg, account, folder, evidence, restart_check)
        return
    if sessions:
        if evidence == ("poweroff", None):
            vm_power.offline(uid, cfg, account)
        return
    data = host.check_config(uid, cfg, account)
    host.service_check(uid, account)
    running = data["VMState"] == "running"
    require(running or data["VMState"] == "poweroff", "Invalid power state")
    preview(uid, cfg, data)
    while True:
        if cpu_trial:
            require(not running and data["cpus"] == cpu_trial[0], "CPU or power state changed after shutdown")
            plan = {"cpus": cpu_trial[1]}
        else:
            plan = settings(data)
            if plan is BACK_TO_RESOURCES:
                continue
        if plan is None:
            print("Preview complete. No VM changes requested.")
            return
        undo = folder/"settings.undo"
        if plan == "Undo":
            require(undo.is_file(), "No prior settings change recorded")
            saved = json.loads(undo.read_text())
            verify(data, saved["after"])
            plan = saved["before"]
        storage = isinstance(plan, str)
        if storage:
            require(running, "Storage automation needs a running guest for SSH verification")
            try:
                vol, disk, ctrl, count, port = volume_plan(plan, folder, cfg, data, uid)
            except nav.Jump as jump:
                if jump.code != nav.PARENT:
                    raise
                continue
            endpoint = hints.prompt("Trusted SSH alias or user@host for guest", hints.destination(uid, data))
            require(re.fullmatch("[A-Za-z0-9_][A-Za-z0-9_.@-]*", endpoint), "Invalid SSH target")
            guest(endpoint, "probe", vol)
            hints.connected(uid, endpoint)
        else:
            previous = {k: data[k] for k in plan if k in data}
            for key in plan:
                if re.fullmatch("nic[1-8]", key):
                    bridge = "bridgeadapter"+key[3:]
                    if data[key] == "bridged":
                        previous[bridge] = data[bridge]
                    else:
                        previous.pop(bridge, None)
            require(previous, "Previous configuration unavailable")
            if "memory" in plan:
                free = int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1])
                extra = int(plan["memory"]) - (int(data["memory"]) if running else 0)
                require(extra <= 0 or extra + 1024 <= free // 1024, "Insufficient available RAM")
            require(previous != plan, "Already configured")
            if "cpus" in plan:
                print(f"Proposed vCPU change: {previous['cpus']} -> {plan['cpus']}")
            else:
                print("Change", previous, "to", plan)
        if plan != "Repair":
            preflight(uid, cfg, account, data, plan)
        print("Target", hostname, uid, cfg, "as", account.pw_name)
        if cpu_trial:
            print("APPLY authorizes the CPU change and verified owner restart. Cancelling leaves the VM off.")
        elif plan != "Repair":
            print("Graceful stop and restart." if running else "VM stays off.")
        print("Network changes can disconnect clients. Detached disks retain data and consume space.")
        if cpu_trial:
            requested = cpu_trial[2]
        else:
            nav.location("Physical host", "16 Resources", "Backup decision")
            try:
                requested = ask_backup("resources")
            except nav.Jump as jump:
                if jump.code != nav.PARENT:
                    raise
                continue
        break
    if requested:
        print("If backup fails, the change stops and the VM may remain powered off.")
    if requested and plan == "Repair":
        preflight(uid, cfg, account, data, plan)
        print("Backup requires a graceful stop and restart before mount repair.")
    if requested and plan == "Unmount":
        print("Backup requires a restart before guest unmount, then another stop and restart.")
    print("Confirm recovery console, tested recovery plan and maintenance window.")
    require(input("Type APPLY "+uid+": ") == "APPLY "+uid, "Cancelled")
    def recheck():
        require(vm_sessions.audit(uid, cfg, account)[0] == data["VMState"],
                "VM session changed. Reopen the session diagnosis.")
        fresh = host.check_config(uid, cfg, account)
        verify(fresh, {k: data[k] for k in data if k in ("VMState", "cpus", "memory", "hardwareuuid")
                       or k.startswith(("nic", "bridgeadapter", '"'))})
        if plan != "Repair" or requested:
            preflight(uid, cfg, account, fresh, plan)

    recheck()
    stopped = False
    if requested:
        full_backup(uid, cfg, account, data, recheck)
        stopped = True
        if plan in ("Repair", "Unmount"):
            host.transition(uid, cfg, account, "start")
            guest(endpoint, "probe", vol, wait=True)
            recheck()
            stopped = False
    if plan == "Repair":
        guest(endpoint, "mount", vol)
        return
    if plan == "Add":
        require(Path("/usr/sbin/mkfs.ext4").is_file(), "Missing host e2fsprogs")
        create(account, disk, vol)
        with (folder/(vol["name"]+".json")).open("x") as out:
            json.dump(vol, out)
    if plan == "Unmount":
        guest(endpoint, "remove", vol)
    if running and not stopped:
        try:
            host.transition(uid, cfg, account, "stop")
        except ValueError as exc:
            # Older installed services may fail their poll during console teardown.
            if "VBOX_E_INVALID_OBJECT_STATE" not in str(exc):
                raise
            require(ctl.check_state(uid, str(cfg))["VMState"] == "poweroff", "Stop incomplete")
    require(vm_sessions.audit(uid, cfg, account)[0] == "poweroff", "Session still active.")
    offline = host.check_config(uid, cfg, account)
    require(offline["VMState"] == "poweroff", "VM must be off")
    host.disk_check(cfg, account)
    backup = folder/(str(time.time_ns())+".vbox")
    backup.write_bytes(cfg.read_bytes())
    print("Saved configuration", backup)
    if storage:
        require(sata(cfg)[:2] == (ctrl, count), "Controller changed")
        removing = plan == "Unmount"
        if removing:
            require(attached(offline, ctrl, port) == vol["medium"], "Attachment changed")
        else:
            require(port not in sata(cfg)[2], "Port occupied")
        if plan == "Reattach" and parked(disk).exists():
            move(account, parked(disk), disk)
        attach(uid, ctrl, count, port, None if removing else disk)
        after = host.check_config(uid, cfg, account)
        require(attached(after, ctrl, port) == ("" if removing else vol["medium"]), "Disk check failed")
        if removing:
            require(str(disk) not in after.values(), "Disk still attached")
            move(account, disk, parked(disk))
    else:
        verify(offline, previous)
        try:
            modify(uid, plan)
            verify(ctl.check_state(uid, str(cfg)), plan)
            tmp = undo.with_suffix(".tmp")
            tmp.write_text(json.dumps({"before": previous, "after": plan}))
            tmp.replace(undo)
        except (ValueError, OSError, subprocess.SubprocessError):
            if ctl.check_state(uid, str(cfg))["VMState"] == "poweroff":
                modify(uid, previous)
                verify(ctl.check_state(uid, str(cfg)), previous)
                print("Restored previous settings")
                if running:
                    host.transition(uid, cfg, account, "start")
            raise
    if cpu_trial:
        vm_power.start(uid, cfg, account, restart_check, plan["cpus"], cpu_trial[3])
    elif running:
        live = host.transition(uid, cfg, account, "start")
        if not storage:
            verify(live, plan)
        if storage and not removing:
            guest(endpoint, "mount", vol, wait=True)
    print("Verified", uid, plan)


if __name__ == "__main__":
    try:
        require(len(sys.argv) <= 2, "Expected at most one inspected VM UUID")
        if sys.argv[1:] == ["--power"]:
            main(power=True)
        elif sys.argv[1:] == ["--sessions"]:
            main(sessions=True)
        else:
            main(selected=str(uuid.UUID(sys.argv[1])) if len(sys.argv) == 2 else None)
    except (ValueError, KeyError, OSError, EOFError, KeyboardInterrupt, subprocess.SubprocessError, ET.ParseError) as exc:
        print(f"Stopped: {exc}. Check VM power and volume state before retrying.", file=sys.stderr, kind="error")
        sys.exit(1)
