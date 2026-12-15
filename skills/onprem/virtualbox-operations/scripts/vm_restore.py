"""Offline extraction rehearsal. No VM registration, guest execution or production writes."""
import hashlib
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

import backup_mount as mounts
import backup_prompts as prompts
import lifecycle as ctl
from vm_backup import digest, inventory, private
import navigation as nav
from console_ui import say as print, ask as input, activity

require = ctl.require
BASE = Path("/var/backups")
GIB = 2**30
STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d{6}\.\d{6}Z")
MENU = ("Discover backup disks", "Mount backup disk read-only", "List available VM backups",
        "Select timestamped backup", "Verify SHA-256 integrity", "Preview restoration",
        "Restore into an isolated directory", "Validate restored VM configuration",
        "Prepare isolated recovery testing", "Unmount backup disk")


def checked(path, directory=False):
    info = path.lstat()
    require(info.st_uid == os.geteuid() and not info.st_mode & 0o077
            and (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
                 and info.st_nlink == 1) and info.st_dev == mounts.TARGET.stat().st_dev,
            "Unexpected backup owner, permissions, file type or device.")
    return path


def catalog():
    root = checked(mounts.TARGET / "VirtualBox-Backups", True)
    entries = []
    for vm in sorted(root.iterdir()):
        try:
            key = str(uuid.UUID(vm.name))
        except ValueError:
            continue
        if key != vm.name:
            continue
        for folder in sorted(checked(vm, True).iterdir(), reverse=True):
            if not STAMP.fullmatch(folder.name):
                continue
            checked(folder, True)
            if all((folder / f).exists() for f in ("vm.tar", "SHA256SUMS")):
                checked(folder / "vm.tar")
                checked(folder / "SHA256SUMS")
                entries.append(folder)
    require(entries, "No completed timestamped backups.")
    return entries


def verify(folder):
    manifest = checked(folder / "SHA256SUMS")
    require(manifest.stat().st_size < 256, "Invalid checksum file.")
    checksum = digest(checked(folder / "vm.tar"))
    require(manifest.read_bytes() == (checksum + "  vm.tar\n").encode(), "Checksum mismatch.")
    print("SHA-256 verified", checksum)
    return checksum


@activity("Scanning archive entries")
def scan(archive):
    paths = set()
    total = 0
    members = []
    for member in archive:
        name = PurePosixPath(member.name)
        if name == PurePosixPath(".") and member.isdir():
            continue
        require(name.parts and not name.is_absolute() and ".." not in name.parts
                and len(name.parts) <= 64 and name not in paths and member.size >= 0
                and (member.isdir() or member.type in (tarfile.REGTYPE, tarfile.AREGTYPE,
                                                        tarfile.GNUTYPE_SPARSE)),
                "Unsafe archive path, duplicate, link or special file.")
        paths.add(name)
        require(len(paths) <= 100000, "Too many archive entries.")
        total += member.size + 4096
        members.append((name, member))
    require(sum(p.suffix == ".vbox" and not m.isdir() for p, m in members) == 1,
            "Expected exactly one VM settings file.")
    return members, total + max(GIB, total // 10)


def capacity(size):
    info = BASE.lstat()
    require(BASE.resolve() == BASE and stat.S_ISDIR(info.st_mode) and
            info.st_uid == os.geteuid() and not info.st_mode & 0o022, "Unsafe restore base.")
    usage = shutil.disk_usage(BASE)
    print("Restore under", BASE, "required GiB", round(size/GIB, 2), "free GiB", round(usage.free/GIB, 2))
    require(usage.free >= size + max(2*GIB, usage.total//10), "Insufficient restore space or host reserve.")


def preview(folder):
    with tarfile.open(folder / "vm.tar", "r:") as archive:
        members, size = scan(archive)
    print("Archive entries", len(members), "VM", folder.parent.name, "timestamp", folder.name)
    capacity(size)


def extract(folder, expected):
    require(verify(folder) == expected, "Backup changed since selection.")
    with tarfile.open(folder / "vm.tar", "r:") as archive:
        members, size = scan(archive)
        capacity(size)
        root = private(BASE / "VirtualBox-Rehearsals")
        stage = Path(tempfile.mkdtemp(prefix=folder.name + "-", suffix=".partial", dir=root))
        print("Private staging directory", stage, flush=True)
        with activity("Extracting and verifying restored files"):
            for name, member in members:
                path = stage / name
                if member.isdir():
                    path.mkdir(mode=0o700, parents=True, exist_ok=True)
                    continue
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                checksum = hashlib.sha256()
                with archive.extractfile(member) as source, path.open("xb") as out:
                    for block in iter(lambda: source.read(4*1024*1024), b""):
                        checksum.update(block)
                        out.write(block)
                    require(out.tell() == member.size, "Truncated archive member.")
                    out.flush()
                    os.fsync(out.fileno())
                require(digest(path) == checksum.hexdigest(), "Restored file mismatch.")
    final = stage.with_suffix("")
    require(not os.path.lexists(final), "Restore path exists.")
    stage.rename(final)
    print("Extracted and compared files under", final)
    return final


def validate(root, uid):
    require(root.resolve() == root and not root.name.endswith(".partial"), "Incomplete restore.")
    configs = list(root.glob("*.vbox"))
    require(len(configs) == 1 and not configs[0].is_symlink() and configs[0].stat().st_size <= 16*1024**2, "Missing or large settings.")
    xml = configs[0].read_bytes()
    require(b"<!DOCTYPE" not in xml.upper(), "Unsupported settings XML.")
    machine = ET.fromstring(xml).find("{*}Machine")
    require(machine is not None and machine.get("uuid", "").strip("{}").lower() == uid
            and machine.find(".//{*}Snapshot") is None and not machine.get("currentSnapshot"),
            "Unexpected VM identity or snapshots.")
    disks = machine.findall("{*}MediaRegistry/{*}HardDisks/{*}HardDisk")
    devices = machine.findall("{*}Hardware//{*}AttachedDevice[@type='HardDisk']")
    require(devices and len(disks) == len(devices), "Check disk inventory.")
    ids = set()
    files = []
    for disk in disks:
        key = str(uuid.UUID(disk.get("uuid", "")))
        name = Path(disk.get("location", ""))
        require(name.name and (name.is_absolute() or name.parent == Path("."))
                and ".." not in name.parts and name.suffix.lower() == ".vdi"
                and disk.get("format", "").upper() == "VDI" and disk.find("{*}HardDisk") is None
                and disk.get("type", "normal").lower() == "normal" and key not in ids,
                "Unsupported or duplicate disk.")
        if name.is_absolute():
            print("Absolute media reference detected. Use only the local copy in a fresh test VM.")
        path = root / name.name
        require(path.is_file() and not path.is_symlink() and path not in files, "Missing or repeated VDI.")
        with path.open("rb") as stream:
            header = stream.read(408)
        require(len(header) == 408 and header[64:68] == bytes.fromhex("7f10dabe")
                and int.from_bytes(header[68:72], "little") == 0x10001
                and int.from_bytes(header[76:80], "little") in (1, 2)
                and str(uuid.UUID(bytes_le=header[392:408])) == key,
                "Unexpected VDI header, version, type or identity.")
        ids.add(key)
        files.append(path)
    attached = {str(uuid.UUID(d.find("{*}Image").get("uuid", ""))) for d in devices
                if d.find("{*}Image") is not None}
    require(ids == attached, "Attached media IDs differ.")
    require(set(files) == {p for p in root.rglob("*") if p.suffix.lower() == ".vdi"},
            "Unattached VDI detected.")
    print("Offline configuration and disk identity checks passed. Guest boot remains untested.")
    return files


def prepare(root, uid):
    files = validate(root, uid)
    print("Creating a private recovery plan. No VM will be registered or booted.")
    target = root.parent / (root.name + ".recovery.txt")
    if not prompts.confirm("Type PLAN to save the isolated test checklist: ", "PLAN"):
        return
    settings = ET.parse(next(root.glob("*.vbox"))).find("{*}Machine/{*}Hardware")
    cpu = settings.find(".//{*}CPU")
    memory = settings.find("{*}Memory")
    firmware = settings.find("{*}Firmware")
    with target.open("x") as out:
        print("Offline test only. Use a separate VirtualBox host with no production storage access.", file=out)
        print("Source VM", uid, "restore", root.name, file=out)
        print("vCPUs", ascii(cpu.get("count")) if cpu is not None else "check settings",
              "MiB", ascii(memory.get("RAMSize")) if memory is not None else "check settings",
              "firmware", ascii(firmware.get("type")) if firmware is not None else "check settings", file=out)
        print("Use private copies of these disks. Recheck hashes after transfer.", file=out)
        for path in files:
            print(digest(path), ascii(path.name), file=out)
        print("Create a new test VM with a unique name and fresh identity. Never register the saved XML.",
              "Review firmware, keys, TPM, storage controllers and attachment order in the saved settings.",
              "Disable all NICs, shared folders, USB passthrough, clipboard and autostart before first boot.",
              "Boot only on the isolated test host. Verify filesystem, database consistency and data freshness.",
              "Record results privately and shut down the test VM. Never attach the production disks.",
              sep="\n", file=out)
    print("Private plan", target)


class Rehearsal:
    def __init__(self):
        self.disk = self.folder = self.sha = self.restored = None

    def mounted(self):
        require(self.disk, "Choose option 2 first.")
        mounts.identity(Path("/"), self.disk)
        require(mounts.mode(self.disk[1]) == "ro", "Read-only inspection mount required.")

    def mount(self):
        items = mounts.candidates(Path("/"))
        index = prompts.choose("Select backup partition", [
            f"/dev/{name} UUID={key} {points or 'unmounted'}" for key, _, name, points in items])
        item = items[index]
        key, number, name, points = item
        src = mounts.identity(Path("/"), item)
        mounts.check_fstab(key, name, src)
        if not points:
            mounts.clean(src)
            require(prompts.confirm(f"Type INSPECT {name} to mount read-only: ", "INSPECT " + name),
                    "Cancelled.")
            mounts.attach(mounts.identity(Path("/"), item), number, False)
        self.folder = self.sha = self.restored = None
        self.disk = (key, number, name, (str(mounts.TARGET),))
        self.mounted()

    def step(self, action):
        if action == 1:
            inventory()
            return
        if action == 2:
            self.mount()
            return
        if action in (8, 9):
            require(self.restored, "Extract a fresh copy with option 7 first.")
            (validate if action == 8 else prepare)(self.restored, self.folder.parent.name)
            return
        self.mounted()
        if action == 10:
            if mounts.detach(self.disk[1], "ro"):
                self.disk = None
            return
        entries = catalog()
        labels = [f"{p.parent.name}  {p.name}  {(p/'vm.tar').stat().st_size/GIB:.2f} GiB" for p in entries]
        if action == 3:
            for line in labels:
                print(line)
        elif action == 4:
            self.folder = entries[prompts.choose("Select timestamp", labels)]
            self.sha = self.restored = None
        else:
            require(self.folder in entries, "Select a completed backup with option 4.")
            if action == 5:
                self.sha = None
                self.sha = verify(self.folder)
                return
            require(self.sha, "Verify the selected backup with option 5.")
            preview(self.folder)
            if action == 7:
                token = "RESTORE " + self.folder.name
                if prompts.confirm("Type " + token + " to write a new private rehearsal copy: ", token):
                    self.mounted()
                    self.restored = None
                    self.restored = extract(self.folder, self.sha)


def main():
    os.umask(0o077)
    ctl.root_owner()
    prompts.enable_editing()
    host = socket.gethostname()
    if not prompts.confirm(f"Confirm recovery host (type {host}, Enter cancels): ", host):
        return
    session = Rehearsal()
    while True:
        icons = "🔎 📥 📋 📅 🔐 👀 📦 ✅ 🧪 📤".split()
        for index, label in enumerate(MENU, 1):
            print(index, label, icon=icons[index - 1])
        print("0 Exit")
        try:
            choice = nav.read("Recovery option: ", "physical host")
        except nav.Jump:
            if session.disk:
                print("Check the backup mount. Exit does not detach it.")
            raise
        if choice == "0":
            if session.disk:
                print("Check the backup mount. Exit does not detach it.")
            return
        if choice not in {str(i) for i in range(1, 11)}:
            continue
        try:
            session.step(int(choice))
        except (OSError, ValueError, KeyError, ET.ParseError, tarfile.TarError, subprocess.SubprocessError) as err:
            print("Step stopped.", err, "Check any partial directory before retrying.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError, ValueError, OSError) as exc:
        print(f"Stopped. Check mount and staging directories. {exc}", file=sys.stderr, kind="error")
        sys.exit(1)
