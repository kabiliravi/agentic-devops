"""Run on the Debian host. Admin orchestration, VM operations as the selected owner."""
import os
import pwd
import socket
import subprocess
import sys
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

import lifecycle as ctl
import vbox_repair as v
import prompt_defaults as hints
from console_ui import say as print, ask as input, ReportStream

require = ctl.require


def registry(account, *, direct_uuid=None):
    entries = {}
    for location in (".config/VirtualBox/VirtualBox.xml", ".VirtualBox/VirtualBox.xml"):
        f = Path(account.pw_dir) / location
        if not f.is_file():
            continue
        for elem in ET.parse(f).iterfind(".//{*}MachineEntry"):
            uid = str(uuid.UUID(elem.attrib["uuid"].strip("{}")))
            source = f.parent / elem.attrib["src"]
            path = source.resolve()
            if uid == direct_uuid:
                require(source == path, "Ownership repair requires a direct settings path without links.")
            require(uid not in entries or entries[uid] == path, "Conflicting VM registries for this account.")
            entries[uid] = path
        break
    return entries


def prior(cfg, uid):
    old = Path(str(cfg)+"-prev")
    if old.is_file() and not old.is_symlink():
        previous, data = v.xmlinfo(old)
        if previous == uid:
            return data["cpus"]
    return None


def check_config(uid, cfg, account):
    actual, saved = v.xmlinfo(cfg)
    require(actual == uid, "Selected registration points to another VM.")
    st = cfg.stat()
    print("Selected",saved["name"],uid,"as",account.pw_name,"file",cfg)
    print("Configuration UID",st.st_uid,"selected UID",account.pw_uid)
    print("Saved vCPUs",saved["cpus"],"previous XML",prior(cfg,uid) or "unknown")
    require(st.st_uid == account.pw_uid, "Config owner differs. No ownership changes made. Verify which account last saved it.")
    require(Path("/dev/vboxdrv").is_char_device(), "No host VirtualBox device. Run in the host terminal.")
    data = ctl.check_state(uid, str(cfg), allow_aborted=True)
    require(saved["cpus"] == data["cpus"], "Saved and live CPU counts disagree. Close stale GUI sessions.")
    for slot in v.slots(saved):
        for field in ("macaddress","bridgeadapter","nictype","nic"):
            key=field+slot
            require(saved[key].lower()==data.get(key,"").lower(), "Live and saved "+key+" differ.")
    print("State",data["VMState"],"verified vCPUs",data["cpus"],"previous XML",prior(cfg,uid) or "unknown")
    for i in v.slots(data):
        print("Bridge",data["bridgeadapter"+i],"model",data["nictype"+i],"MAC",data["macaddress"+i])
    return data


def disk_check(cfg, account, *, running=False):
    root = ET.parse(cfg).getroot()
    disks = {e.get("uuid"):e.get("location") for e in root.iterfind(".//{*}HardDisk")}
    attached = root.findall("{*}Machine/{*}Hardware//{*}AttachedDevice[@type='HardDisk']/{*}Image")
    require(attached, "No attached disk found. Check this VM manually.")
    for item in attached:
        loc = disks.get(item.get("uuid"))
        require(loc,"Unknown attached disk. Check external media before starting.")
        disk = (cfg.parent / loc).resolve()
        require(disk.is_file(),"Missing VM disk or unmounted filesystem.")
        if disk.stat().st_mode & 0o002:
            print("Warning: disk is writable by other users. Review host permissions separately.",disk)
        for path in (cfg,cfg.parent,disk):
            ctl.command(*ctl.owner_command(account,"/usr/bin/test","-w",str(path)))
        if running:
            continue  # A running VM normally holds its attached disks open.
        result=subprocess.run(["/usr/bin/fuser","-s",str(disk)],cwd="/",timeout=15)
        require(result.returncode==1, "Disk open or busy. No second launch allowed.")


def service_check(uid, account):
    unit,_ = ctl.paths(uid)
    if unit.exists() or unit.is_symlink():
        require(ctl.managed(unit,uid) and "User="+str(account.pw_uid) in unit.read_text().splitlines(),
                "A different boot unit or account owns this VM. Review the unit before continuing.")
        return unit
    return None


def transition(uid, cfg, account, action):
    unit = service_check(uid,account)
    if action=="start":
        disk_check(cfg, account)
        if unit and ctl.active(unit):
            raise ValueError("Stale active service. Resolve service ownership before starting.")
    if unit and (action=="start" or ctl.active(unit)):
        ctl.command(ctl.CTL,action,unit.name,timeout=330)
    else:
        ctl.operate(uid,action,str(cfg))
    data=check_config(uid,cfg,account)
    require(data["VMState"]==("running" if action=="start" else "poweroff"),"Unexpected final state.")
    return data


def recover(uid, cfg, account, folder, data):
    print("VirtualBox reports aborted. No settings will be changed. A boot can trigger guest filesystem recovery.")
    print("A configuration backup does not protect disk contents. Confirm a usable backup and console access.")
    if input("Type RECOVER for one headless start under the selected owner or Enter to cancel: ") != "RECOVER":
        return
    require(not service_check(uid,account),"Managed unit exists. Inspect its state and journal first.")
    current=check_config(uid,cfg,account)
    require(current["VMState"]=="aborted" and current["cpus"]==data["cpus"]
            and v.identity(current)==v.identity(data), "Settings changed. Recheck the VM.")
    disk_check(cfg,account)
    with cfg.open("rb") as src:
        st=os.fstat(src.fileno())
        require(st.st_uid==account.pw_uid and st.st_size<16*1024*1024,"Check configuration ownership or size.")
        dest=folder/(str(time.time_ns())+".pre-recovery.vbox.backup")
        with dest.open("xb") as out:
            out.write(src.read())
    print("Private XML backup",dest)
    ctl.operate(uid,"start",str(cfg),recovery=True)
    booted=check_config(uid,cfg,account)
    require(booted["VMState"]=="running" and booted["cpus"]==data["cpus"]
            and v.identity(booted)==v.identity(data),"Verify post-start state and settings from the console.")
    v.report(booted,15)
    if input("Guest booted? Compare SSH and process timing now? [Y/n] ").lower() in ("","y","yes"):
        v.compare(booted)
    print("Recovery complete. Check application access. Use v later for verification and optional startup setup.")


def workflow(uid,cfg,account,folder):
    data=check_config(uid,cfg,account)
    unit=service_check(uid,account)
    if data["VMState"]=="aborted":
        return recover(uid,cfg,account,folder,data)
    print("Enter Audit only", icon="🔍")
    print("t Verify CPU and start", icon="🟢")
    print("n VirtIO trial", icon="🌐")
    print("r Undo trial", icon="↩️")
    print("s ACPI shutdown", icon="🛑")
    print("v Verify running guest and finish", icon="✅")
    print("d Disable future boot", icon="🚫")
    print("p Audit and secure VDI permissions", icon="🔐")
    print("u Undo permission change", icon="🔙")
    choice=input("Action: ").strip().lower()
    if choice in ("p","u"):
        from permissions import permissions
        permissions(uid,cfg,account,folder,data,undo=choice=="u")
        return
    if not choice:
        return
    if choice=="d":
        require(unit,"No managed unit for this account.")
        if input("Type DISABLE to disable future boot without stopping this guest: ")=="DISABLE":
            ctl.command(ctl.CTL,"disable",unit.name)
        return
    require(choice in ("s","t","n","r","v"),"Unknown action")
    pending=folder/"pending.json"
    count=None
    if choice=="t":
        count=int(input("Expected number of vCPUs for this trial: "))
        require(1<=count<=int(data["cpus"]),"Enter an equal or lower count. No automatic CPU increases.")
        if count!=int(data["cpus"]):
            require(not pending.exists(),"Resolve the pending trial before another change.")
            print("Expected",count,"but live and saved settings show",data["cpus"],". A reduction may reduce throughput.")
        else:
            print("CPU count already correct. No CPU edit needed.")
    if choice=="n":
        require(not pending.exists(),"Resolve the pending trial before another change.")
    if choice=="r":
        require(pending.is_file(),"No recorded trial. A manually edited CPU count has no automatic rollback.")
    edit=choice in ("n","r") or (choice=="t" and count!=int(data["cpus"]))
    if edit and data["VMState"]=="running":
        print("Requested offline trial",choice,"requires a clean stop first. A cancelled change leaves the guest off.")
    if data["VMState"]=="running" and (edit or choice=="s"):
        if input("This interrupts guest services. Confirm maintenance window and console. Type SHUTDOWN: ")!="SHUTDOWN":
            return
        data=transition(uid,cfg,account,"stop")
    if choice=="s":
        return
    if data["VMState"]=="poweroff":
        require(choice!="v","Select t to start first.")
        if edit:
            disk_check(cfg,account)
            v.change(uid,folder,"c" if choice=="t" else choice,count if choice=="t" else None)
            data=check_config(uid,cfg,account)
        if choice=="t":
            require(int(data["cpus"])==count,"CPU verification failed.")
        print("Headless start as",account.pw_name,"with",data["cpus"],"vCPUs. Guest services will become reachable.")
        if input("Type START to boot and collect diagnostics: ")!="START":
            return
        data=transition(uid,cfg,account,"start")
    print("Sampling host and bridge while the guest runs.")
    v.report(data,15)
    if input("Guest booted? Compare SSH and process timing now? [Y/n] ").lower() in ("","y","yes"):
        v.compare(data)
    if input("Have you verified workload, network and console access? [y/N] ").lower()!="y":
        print("No acceptance or boot setup. Relaunch with v after testing.")
        return
    if pending.exists():
        v.accept(uid,folder,check_config(uid,cfg,account))
    if input("Enable headless startup on future host boots under this same account? [y/N] ").lower()=="y":
        ctl.install(uid,check_config(uid,cfg,account),account.pw_dir)


def boot_check(uid,account):
    unit=service_check(uid,account)
    require(unit is not None,"No managed startup unit. Resolve boot readiness before shutdown.")
    _,helper=ctl.paths(uid)
    require(helper.is_file() and not helper.is_symlink() and helper.stat().st_uid==0
            and not helper.stat().st_mode & 0o022, "Missing or unsafe startup helper.")
    ctl.command(*ctl.owner_command(account,"/usr/bin/test","-r",str(helper)))
    require(ctl.command(ctl.CTL,"is-enabled",unit.name)=="enabled","Persistent startup is not enabled.")
    props=ctl.command(ctl.CTL,"show",unit.name,"-p","LoadState","-p","ActiveState",
                      "-p","User","-p","NeedDaemonReload")
    fields=dict(line.split("=",1) for line in props.splitlines() if "=" in line)
    require(fields.get("LoadState")=="loaded" and fields.get("NeedDaemonReload")=="no"
            and fields.get("User") in (str(account.pw_uid),account.pw_name),
            "Check loaded unit, effective user and daemon reload status.")
    state=fields.get("ActiveState")
    require(state in ("active","inactive"),"Unexpected systemd state. Review the service first.")
    print("Boot unit",unit.name,"enabled, currently",state)
    return state


def pre_reboot(uid,cfg,account):
    data=check_config(uid,cfg,account)
    require(data["VMState"] in ("running","poweroff"),"Unexpected VM state. Inspect the guest console.")
    state=boot_check(uid,account)
    if data["VMState"]=="running":
        print("This will interrupt services on the selected guest. The host will stay on.")
        print("Stop method:", "systemd ExecStop" if state=="active" else "direct ACPI as the selected owner")
        require(input("Confirm backup, maintenance window and console access. Type SHUTDOWN: ")=="SHUTDOWN",
                "Cancelled. No shutdown requested.")
        transition(uid,cfg,account,"stop")
    require(ctl.check_state(uid,str(cfg))["VMState"]=="poweroff","Power-off not verified.")
    disk_check(cfg,account)
    require(boot_check(uid,account)=="inactive","Unit still active. Review before rebooting.")
    require(not ctl.command(ctl.VBOX,"list","runningvms").strip(),"Other guests are running under this account.")
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            process=(proc/"comm").read_text().strip()
        except (FileNotFoundError,ProcessLookupError):
            continue
        require(process not in ("VirtualBoxVM","VBoxHeadless","VBoxSDL"),
                "A VirtualBox guest process remains. Review all host accounts before rebooting.")
    print("PRE-REBOOT PASS: guest powered off, disks released, startup enabled. Host reboot left to operator.")


def main():
    require(sys.argv[1:] in ([],["--pre-reboot"],["--post-boot"],["--post-boot","--kvm-only"]),"Unexpected launcher arguments")
    ctl.root_owner()
    host=socket.gethostname()
    print("Debian host",host)
    hints.confirm_host()
    if sys.argv[1:] == ["--post-boot", "--kvm-only"]:
        import post_boot
        sys.exit(0 if post_boot.kvm() else 2)
    account=hints.owner(registry)
    ctl.owner=account
    selected=registry(account)
    root=registry(pwd.getpwuid(0)) if account.pw_uid else {}
    entries=list(selected.items())
    index=v.select([f"{uid}  {cfg}" for uid,cfg in entries], default=hints.vm_index(selected, account.pw_name))
    uid,cfg=entries[index]
    hints.selected(uid, account.pw_name)
    if sys.argv[1:] == ["--post-boot"]:
        import post_boot
        require(root.get(uid, cfg) == cfg, "Conflicting root registration.")
        sys.exit(post_boot.audit(uid, cfg, account))
    folder=v.base/uid
    folder.mkdir(parents=True,exist_ok=True)
    report=folder/("auto-"+str(time.time_ns())+".log")
    sys.stdout = ReportStream(sys.stdout, report)
    print("Report",report)
    if uid in root:
        require(root[uid]==cfg,"Same UUID but different root configuration. Resolve before continuing.")
        print("Shared registration with UID 0. Use only the selected account. Do not launch from another session.")
    require(cfg.is_file(),"VM file unavailable")
    if sys.argv[1:]:
        pre_reboot(uid,cfg,account)
    else:
        workflow(uid,cfg,account,folder)


if __name__=="__main__":
    try:
        main()
    except (ValueError,KeyError,OSError,subprocess.SubprocessError,ET.ParseError,EOFError,KeyboardInterrupt) as exc:
        print("Stopped:",exc,file=sys.stderr)
        sys.exit(1)
