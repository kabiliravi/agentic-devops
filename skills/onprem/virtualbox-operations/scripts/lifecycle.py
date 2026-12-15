"""Account-aware VirtualBox lifecycle and optional per-VM Debian boot unit."""
import os
import pwd
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
# The installed systemd copy runs standalone without the interactive UI.
if __name__ == "__main__":
    from contextlib import nullcontext as activity
else:
    from console_ui import say as print, ask as input, activity

VBOX = "/usr/bin/VBoxManage"
CTL = "/usr/bin/systemctl"
UNITS = Path("/etc/systemd/system")
HELPERS = Path("/usr/local/libexec")
MARK = "# Managed by virtualbox-debian for "


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


# Only the interactive root launcher selects another account. Installed
# systemd helpers already run with the configured numeric UID.
owner = None


def owner_command(account, *argv):
    return ("/usr/sbin/runuser", "-u", account.pw_name, "--", "/usr/bin/env", "-i",
            "HOME="+account.pw_dir, "USER="+account.pw_name, "LOGNAME="+account.pw_name,
            "LC_ALL=C", "PATH=/usr/sbin:/usr/bin:/sbin:/bin", *argv)


def command(*args, timeout=30):
    if args[0] == VBOX and owner is not None and owner.pw_uid != os.geteuid():
        args = owner_command(owner, *args)
    with activity("Waiting for host command"):
        proc = subprocess.run(args, text=True, capture_output=True, timeout=timeout, cwd="/")
    require(proc.returncode == 0, proc.stderr.strip() or proc.stdout.strip() or "Command failed")
    return proc.stdout.strip()


def root_owner():
    require(os.geteuid() == 0, "Use the host root login only for VMs registered by that account.")
    home = pwd.getpwuid(0).pw_dir
    require(os.environ.get("HOME") == home, "Use a root login shell with its normal HOME.")
    require(not any(os.environ.get(k) for k in ("VBOX_USER_HOME", "XDG_CONFIG_HOME", "VBOX_IPC_SOCKETID")),
            "Custom VirtualBox session paths detected. Resolve the owner/session before using this helper.")
    return home


def name(uid):
    require(str(uuid.UUID(uid)) == uid, "Invalid VM UUID")
    return "vbox-debian-" + uid


def check_state(uid, expected=None, *, allow_aborted=False):
    name(uid)
    raw = command(VBOX, "showvminfo", uid, "--machinereadable")
    data = {}
    for line in raw.splitlines():
        key, _, value = line.partition("=")
        data[key] = value.strip('"')
    require(data.get("UUID", "").strip("{}").lower() == uid, "Registration mismatch")
    cfg = Path(data["CfgFile"])
    require(cfg.is_file(), "VM settings unavailable. Check mounted filesystems.")
    if expected:
        require(str(cfg) == expected, "VM settings moved. Review the boot service.")
    state = data["VMState"]
    require(state in ("running", "poweroff") or (allow_aborted and state=="aborted"), "Unexpected state "+state+". Inspect the console.")
    running = uid in command(VBOX, "list", "runningvms").lower()
    require(running == (state == "running"), "VirtualBox state mismatch. Check the VM owner/session.")
    if not running:
        for p in Path("/proc").glob("[0-9]*"):
            try:
                if (p/"comm").read_text().strip() not in ("VBoxHeadless","VirtualBoxVM","VBoxSDL"):
                    continue
                args = (p/"cmdline").read_bytes().decode(errors="replace").split("\0")
                require(uid not in " ".join(args).lower() and data["name"] not in args,
                        "Active VM process despite offline state. Resolve the session before proceeding.")
            except PermissionError:
                raise ValueError("Cannot verify other VM processes. Inspect the host before starting.")
            except (FileNotFoundError, ProcessLookupError):
                continue
    return data


def operate(uid, action, cfg, *, recovery=False):
    data = check_state(uid, cfg, allow_aborted=recovery)
    if recovery:
        require(action=="start" and data["VMState"]=="aborted", "State changed before recovery. Recheck VM.")
    want = {"start":"running","stop":"poweroff"}[action]
    if data["VMState"] == want:
        print("Already", want)
        return
    if action == "start":
        command(VBOX, "startvm", uid, "--type", "headless", timeout=120)
    else:
        command(VBOX, "controlvm", uid, "acpipowerbutton")
    deadline = time.monotonic() + (180 if action == "stop" else 60)
    with activity("Waiting for guest power state"):
        while time.monotonic() < deadline:
            time.sleep(2)
            try:
                raw = command(VBOX, "showvminfo", uid, "--machinereadable")
            except ValueError as error:
                # The console can disappear while ACPI shutdown releases its session.
                if action == "stop" and "VBOX_E_INVALID_OBJECT_STATE" in str(error):
                    continue
                raise
            if action=="start" and 'VMState="aborted"' in raw.splitlines():
                raise ValueError("Startup returned to aborted. Inspect the newest VBox.log before retrying.")
            if 'VMState="'+want+'"' in raw.splitlines():
                try:
                    if check_state(uid, cfg)["VMState"] == want:
                        print("Verified", uid, want)
                        return
                except ValueError:
                    continue
    raise ValueError("State not confirmed in time. Check the console. No forced power-off requested.")


def unit_text(uid, cfg, home, account_uid=0):
    stem = name(uid)
    # Restrict values interpolated into unit directives and command lines.
    for path in (cfg, home):
        require(re.fullmatch(r"/[A-Za-z0-9_./ +:-]+", path), "Unsupported path for boot unit")
    helper = HELPERS / (stem+".py")
    return f"""{MARK}{uid}
[Unit]
Description=Headless VirtualBox guest {uid}
Wants=network-online.target
After=network-online.target vboxdrv.service systemd-modules-load.service
RequiresMountsFor="{Path(cfg).parent}" "{home}" "{helper.parent}"

[Service]
Type=oneshot
RemainAfterExit=yes
User={int(account_uid)}
Environment="HOME={home}"
UMask=0077
ExecStart=/usr/bin/python3 -I {helper} start {uid} "{cfg}"
ExecStop=/usr/bin/python3 -I {helper} stop {uid} "{cfg}"
TimeoutStartSec=300
TimeoutStopSec=300
KillMode=process

[Install]
WantedBy=multi-user.target
"""


def paths(uid):
    stem = name(uid)
    return UNITS/(stem+".service"), HELPERS/(stem+".py")


def managed(unit, uid):
    return (unit.is_file() and not unit.is_symlink()
            and unit.read_text().startswith(MARK+uid+"\n"))


def active(unit):
    return command(CTL,"show","-p","ActiveState","--value",unit.name) == "active"


def secure_directory(directory):
    for parent in (directory, *directory.parents):
        require(parent.stat().st_uid == 0 and not parent.stat().st_mode & 0o022,
                "Unsafe permissions on "+str(parent))


def install(uid, data, home):
    unit, helper = paths(uid)
    account_uid = owner.pw_uid if owner is not None else 0
    text = unit_text(uid, data["CfgFile"], home, account_uid)
    require(all(data.get(k,"off").lower() not in ("on","true","1","enabled") for k in ("autostart-enabled","autostartenabled","AutostartEnabled")),
            "VirtualBox autostart already enabled. Avoid competing owners.")
    if managed(unit,uid):
        require(unit.read_text()==text and helper.is_file() and not helper.is_symlink(),
                "Managed files differ. Inspect before enabling.")
        print("Re-enable existing service",unit.name,"for future boots without starting it now.")
        if input("Type ENABLE to proceed: ")=="ENABLE":
            command(CTL,"enable",unit.name)
            print(command(CTL,"is-enabled",unit.name))
        return
    require(not os.path.lexists(helper) and not os.path.lexists(unit), "Existing files found. Refusing overwrite.")
    require(command(CTL,"show","-p","LoadState","--value",unit.name)=="not-found",
            "A unit with this name already exists.")
    print(f"Host boot will start this UUID headless as UID {account_uid}. Host shutdown will request ACPI shutdown.")
    print("Files:", unit, helper)
    print("No immediate start. Boot needs mounted storage, working drivers and no competing autostart.")
    print("Confirm recovery console, backup and guest ACPI support. A hanging guest may delay shutdown.")
    if input("Type ENABLE to install and enable, or press Enter to skip: ") != "ENABLE":
        return
    check_state(uid, data["CfgFile"])
    helper.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    secure_directory(helper.parent)
    secure_directory(unit.parent)
    created = []
    enabled = False
    try:
        for dest, content, mode in ((helper, Path(__file__).read_text(), 0o755 if account_uid else 0o700),(unit,text,0o644)):
            with dest.open("x") as stream:
                created.append(dest)
                stream.write(content)
            dest.chmod(mode)
        command("/usr/bin/systemd-analyze","verify",str(unit),timeout=60)
        command(CTL,"daemon-reload")
        enabled = True
        command(CTL,"enable",unit.name)
        require(command(CTL,"is-enabled",unit.name)=="enabled","Enable verification failed.")
    except (Exception, KeyboardInterrupt):
        if enabled:
            command(CTL,"disable",unit.name)
        for dest in reversed(created):
            dest.unlink()
        command(CTL,"daemon-reload")
        raise
    print("Enabled for next boot:", unit.name, "Current VM power state unchanged.")


def offer(uid, folder):
    if (folder/"pending.json").exists():
        print("Boot setup deferred until the pending trial is resolved.")
        return
    if input("Have all fixes passed? Create a Debian boot service for this VM? [y/N] ").lower()=="y":
        home = root_owner()
        data = check_state(uid)
        print("Selected",data["name"],uid)
        install(uid, data, home)


def lifecycle(uid, folder, action):
    home = root_owner()
    data = check_state(uid)
    unit, helper = paths(uid)
    print("Target",data["name"],uid,"state",data["VMState"],"host UID 0")
    if action=="b":
        offer(uid,folder)
        return
    if action=="d":
        require(managed(unit,uid),"No matching managed service.")
        print("Disable boot for",unit.name,"without stopping the guest. Unit files remain installed.")
        if input("Type DISABLE to confirm: ")=="DISABLE":
            command(CTL,"disable",unit.name)
            print("Disabled. Re-enable later with systemctl enable",unit.name)
        return
    start=action=="h"
    require(action in ("h","s"),"Unexpected action")
    if data["VMState"]==("running" if start else "poweroff"):
        print("Already in requested state. Nothing changed.")
        return
    print("Start in the background as root using the existing configuration." if start else
          "Request a normal guest shutdown. This interrupts guest services. No forced fallback.")
    phrase="START" if start else "SHUTDOWN"
    if input("Confirm maintenance window and console access. Type "+phrase+" to proceed: ")!=phrase:
        return
    if managed(unit,uid) and (start or active(unit)):
        if start and active(unit):
            raise ValueError("Unit active but VM off. Verify the guest is off and stop the stale unit first.")
        command(CTL,"start" if start else "stop",unit.name,timeout=330)
        require(check_state(uid)["VMState"]==("running" if start else "poweroff"),"Check service journal.")
        print("Verified",uid,"running" if start else "poweroff")
    else:
        operate(uid,"start" if start else "stop",data["CfgFile"])
    if start:
        print("Verify guest access and workload before enabling automatic startup.")
        if not managed(unit,uid):
            offer(uid,folder)


if __name__=="__main__":
    require(os.environ.get("HOME")==pwd.getpwuid(os.geteuid()).pw_dir, "Wrong account home")
    require(len(sys.argv)==4 and Path(__file__).resolve()==paths(sys.argv[2])[1],
            "Use the interactive skill launcher.")
    operate(sys.argv[2],sys.argv[1],sys.argv[3])
