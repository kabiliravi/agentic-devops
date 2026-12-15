"""Preview, apply and reverse scoped mode changes on owner-controlled local VDIs."""
import json
import os
import stat
import time
import xml.etree.ElementTree as ET
from contextlib import ExitStack
from pathlib import Path

from lifecycle import require
from console_ui import say as print, ask as input


def local_disks(cfg, uid, data):
    machine = ET.parse(cfg).find("{*}Machine")
    require(machine is not None and machine.get("uuid", "").strip("{}")==uid,
            "Unexpected VM identity")
    media = {e.get("uuid"): e for e in machine.findall("{*}MediaRegistry/{*}HardDisks/{*}HardDisk")}
    paths = []
    for attached in machine.findall("{*}Hardware//{*}AttachedDevice[@type='HardDisk']"):
        image = attached.find("{*}Image")
        disk = media.get(image.get("uuid")) if image is not None else None
        require(disk is not None and disk.get("format","").upper()=="VDI"
                and disk.get("type","Normal").lower()=="normal"
                and disk.find("{*}HardDisk") is None,
                "Only ordinary, non-differencing local VDI attachments are supported.")
        path = Path(disk.attrib["location"])
        if not path.is_absolute():
            path = cfg.parent/path
        require(path.parent==cfg.parent and path.suffix.lower()==".vdi" and str(path) in data.values(),
                "Expected a direct local VDI matching the live VirtualBox inventory.")
        require(path not in paths,"Repeated attachment. Review shared storage manually.")
        paths.append(path)
    require(paths,"No local attachments found.")
    return paths


def pin(stack, path, owner, parent=None):
    flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
    if parent is None:
        flags |= os.O_DIRECTORY
    fd=os.open(path if parent is None else path.name, flags, dir_fd=parent)
    stack.callback(os.close,fd)
    meta=os.fstat(fd)
    require(meta.st_uid==owner, "Ownership mismatch for "+str(path)+". No chown performed.")
    require(stat.S_ISDIR(meta.st_mode) if parent is None else
            stat.S_ISREG(meta.st_mode) and meta.st_nlink==1, "Unexpected file type or hard links.")
    require(not set(os.listxattr(fd)).intersection({"system.posix_acl_access","system.posix_acl_default"}),
            "Extended ACL detected. Review separately.")
    mode=stat.S_IMODE(meta.st_mode)
    target=0o700 if parent is None else 0o600
    require(not mode & 0o6000 and mode & target == target,
            "Unexpected special bits or missing owner access. Review manually.")
    return fd,dict(path=str(path),dev=meta.st_dev,ino=meta.st_ino,owner=owner,old=mode,new=target)


def verify(fd, row, expected):
    meta=os.fstat(fd)
    actual=os.stat(row["path"],follow_symlinks=False)
    require((meta.st_dev,meta.st_ino)==(actual.st_dev,actual.st_ino)==(row["dev"],row["ino"])
            and meta.st_uid==row["owner"] and stat.S_IMODE(meta.st_mode)==expected
            and (stat.S_ISDIR(meta.st_mode) or meta.st_nlink==1),
            "Path, ownership or mode changed. Review "+row["path"])


def apply(rows):
    changed=[]
    try:
        for fd,row in rows:
            verify(fd,row,row["old"])
            os.fchmod(fd,row["new"])
            changed.append((fd,row))
            verify(fd,row,row["new"])
    except (Exception,KeyboardInterrupt):
        for fd,row in reversed(changed):
            verify(fd,row,row["new"])
            os.fchmod(fd,row["old"])
        raise


def permissions(uid,cfg,account,folder,data,undo=False):
    require(cfg.stat().st_uid==account.pw_uid and cfg.parent!=Path(account.pw_dir)
            and not cfg.parent.is_mount(), "Check configuration ownership or shared directory.")
    manifest=folder/"permissions.json"
    print("Selected VM",uid,"on-disk owner UID",account.pw_uid,"state",data["VMState"])
    with ExitStack() as stack:
        directory=pin(stack,cfg.parent,account.pw_uid)
        disks=[pin(stack,path,account.pw_uid,directory[0]) for path in local_disks(cfg,uid,data)]
        records=disks+[directory]
        if not undo:
            print("Preview of available changes, including optional folder protection")
            for _,row in records:
                print("%04o -> %04o"%(row["old"],row["new"]),row["path"])
        if undo:
            require(manifest.is_file() and not manifest.is_symlink(),"No saved permission change.")
            record=json.loads(manifest.read_text())
            require(record["uuid"]==uid,"Wrong rollback record.")
            selected=[]
            for old in record["files"]:
                pair=next((item for item in records if item[1]["path"]==old["path"]),None)
                require(pair is not None,"Disk list changed. Review manually.")
                fd,row=pair
                require(all(row[k]==old[k] for k in ("dev","ino","owner","new"))
                        and row["old"]==old["new"] and old["old"] & ~0o1777 == 0,
                        "File or permissions changed after repair. Refusing rollback.")
                selected.append((fd,dict(row,new=old["old"])))
            print("Rollback may restore public read and write access. Actual rollback plan:")
            for _,row in selected:
                print("%04o -> %04o"%(row["old"],row["new"]),row["path"])
            if input("Type RESTORE to undo only these modes, or Enter to cancel: ")!="RESTORE":
                return
            apply(selected)
            manifest.rename(folder/(str(time.time_ns())+".restored-permissions.json"))
        else:
            if manifest.exists():
                print("Previous permission record retained. Use u to review rollback. No new changes.")
                return
            print("No VM shutdown or ownership changes. Existing open handles retain access.")
            print("Other accounts, including backup jobs, may lose access. Confirm private disks and a usable backup.")
            choice=input("Type DISK for VDIs only, PRIVATE to include the dedicated VM folder, or Enter for audit only: ")
            if choice not in ("DISK","PRIVATE"):
                return
            if choice=="PRIVATE":
                require(list(cfg.parent.glob("*.vbox"))==[cfg],"Only a single-VM directory can be restricted.")
            selected=[pair for pair in (records if choice=="PRIVATE" else disks) if pair[1]["old"]!=pair[1]["new"]]
            if not selected:
                print("Requested modes already set.")
                return
            with manifest.open("x") as f:
                json.dump(dict(uuid=uid,files=[r for _,r in selected]),f,indent=2)
                f.flush()
                os.fsync(f.fileno())
            print("Original modes recorded in",manifest)
            try:
                apply(selected)
            except (Exception,KeyboardInterrupt):
                for fd,row in selected:
                    verify(fd,row,row["old"])
                manifest.rename(folder/(str(time.time_ns())+".failed-permissions.json"))
                raise
        for fd,row in selected:
            verify(fd,row,row["new"])
            print("Verified %04o"%row["new"],row["path"])
