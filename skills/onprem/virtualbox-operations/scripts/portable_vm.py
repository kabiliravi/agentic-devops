"""Host-owner operations using the locally installed VirtualBox CLI."""
import getpass
import hashlib
import os
import platform
import re
import shutil
import stat
import subprocess
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from backup_prompts import choose, confirm
from diagnosis import vbox as binary
import prompt_defaults as hints
import navigation as nav
from console_ui import say as print, ask as input, activity, hash_blocks

FAMILIES = {
    "Debian and derivatives": ["Debian", "Ubuntu", "Linux Mint", "Kali", "Pop!_OS", "MX Linux", "Raspberry Pi OS"],
    "Windows": ["Windows 7", "Windows 8", "Windows 8.1", "Windows 10", "Windows 11", "Windows Server"],
    "RPM and other Linux": ["Fedora", "Red Hat", "CentOS", "Rocky", "AlmaLinux", "Oracle Linux", "openSUSE", "Arch", "Other Linux"],
    "BSD": ["FreeBSD", "NetBSD", "OpenBSD", "DragonFly"],
    "Other or unknown": ["Debian"],
}
ROOT = Path.home() / "Agentic-VMs"
GIB = 1024**3


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


@activity("Waiting for VirtualBox")
def run(*args, secret=None, timeout=90):
    tool = binary()
    need(tool, "VBoxManage unavailable. Check the host platform and installed CLI.")
    proc = subprocess.run([tool, *map(str, args)], input=secret, capture_output=True,
                          encoding="utf-8", errors="replace", timeout=timeout)
    need(proc.returncode == 0, f"VBoxManage {args[0]} failed ({proc.returncode}). Recheck host drivers, ownership and inventory.")
    return proc.stdout


@activity("Checking unattended installer support")
def detect_installer(medium, osid):
    tool = binary()
    need(tool, "VBoxManage unavailable.")
    result = subprocess.run([tool, "unattended", "detect", "--iso=" + str(medium), "--machine-readable"],
                            capture_output=True, encoding="utf-8", errors="replace", timeout=90)
    fields = {}
    for line in result.stdout.splitlines():
        key, sep, value = line.partition("=")
        if sep:
            fields[key.strip()] = value.strip().strip('"').strip()
    support = fields.get("IsInstallSupported", fields.get("IsSupported", "")).lower()
    if result.returncode:
        # VBoxManage 7.2.22 maps Ubuntu 26.04 Server to Ubuntu25_64 with partial detection.
        partial = (result.returncode == 1 and "E_NOTIMPL" in result.stderr
                   and "DetectIsoOS()" in result.stderr and osid == "Ubuntu_64"
                   and fields.get("OSTypeId") == "Ubuntu25_64"
                   and fields.get("OSFlavor") == "Ubuntu-Server"
                   and fields.get("OSVersion", "").startswith("26.04.")
                   and support == "on")
        need(partial, "Installer detection failed. ISO retained. No VM created. "
             "Check the guest profile or use prepared self-installing media.")
        print("Partial Ubuntu 26.04 detection. VirtualBox reports unattended support using Ubuntu25_64. "
              "The installation preview must still pass.", kind="warn")
    need(fields and support in ("on", "true", "1", "yes"),
         "Unattended support unconfirmed. Use a prepared self-installing ISO or VDI.")


def machines():
    return {str(uuid.UUID(uid)): name for name, uid in re.findall(
        r'^"(.*)" \{([\da-fA-F-]+)\}$', run("list", "vms"), re.M)}


def info(uid):
    data = {}
    for line in run("showvminfo", uid, "--machinereadable").splitlines():
        key, sep, value = line.partition("=")
        if sep:
            data[key.strip('"')] = value.strip('"')
    need(data.get("UUID", "").strip("{}").lower() == uid, "VM identity changed.")
    cfg = Path(data["CfgFile"])
    need(cfg.is_file() and not cfg.is_symlink(), "VM configuration missing or linked.")
    running = "{" + uid + "}" in run("list", "runningvms").lower()
    need((data["VMState"] == "running") == running, "VM state mismatch. Inspect owner sessions.")
    return data


def pick():
    entries = list(machines().items())
    import getpass
    login = getpass.getuser()
    default = hints.vm_index([u for u,_ in entries], login)
    uid, name = entries[choose("VM number", [f"{ascii(n)} {u}" for u, n in entries], default=default)]
    data = info(uid)
    hints.remember("owner:" + login, vm=uid)
    print("VM", ascii(name), uid, data["VMState"], data.get("cpus"), "CPUs", data.get("memory"), "MiB")
    return uid, data


def power(uid, start):
    initial, target = ("poweroff", "running") if start else ("running", "poweroff")
    need(info(uid)["VMState"] == initial, f"Requires state {initial}.")
    action = "START" if start else "ACPI"
    print("Start headless. Guest services may become available." if start else
          "Graceful ACPI shutdown interrupts services. No forced fallback.")
    token = action + " " + uid
    need(confirm("Confirm maintenance and recovery access. Type " + token + ": ", token), "Cancelled.")
    need(info(uid)["VMState"] == initial, "VM state changed.")
    if start:
        run("startvm", uid, "--type", "headless", timeout=180)
    else:
        run("controlvm", uid, "acpipowerbutton")
    with activity("Waiting for guest power state"):
        for _ in range(90):
            if info(uid)["VMState"] == target:
                print("Verified", target)
                return
            time.sleep(2)
    raise ValueError("Timed out. Recheck state before another operation.")


def profiles(text, arm):
    entries = []
    for line in text.splitlines():
        match = re.fullmatch(r"\s*ID(?:\s*/\s*Description)?\s*:\s*(\S+)(?:\s+--\s+(.+))?\s*", line, re.I)
        if match:
            entries.append((match[1], match[2] or match[1]))
        elif entries and line.strip().startswith("Description:"):
            entries[-1] = (entries[-1][0], line.split(":", 1)[1].strip())
    return [(key, desc) for key, desc in entries if ("arm" in key.lower()) == arm
            and not key.lower().startswith("macos")]


def profile(arm):
    import install_media
    families = list(FAMILIES)
    group = families[choose("Guest family", families)]
    options = FAMILIES[group]
    wanted = options[choose("Guest distribution", options)]
    source = None
    if choose("Installation source", ["Find versions online and select an ISO", "Use local ISO or VDI"],
              default="1") == 0:
        try:
            source = install_media.discover(wanted, arm)
        except (OSError, ValueError) as error:
            if str(error) == "Cancelled":
                raise
            print("No usable online listing. Check the publisher and use local media or retry.")
            need(confirm("Type LOCAL to continue with your own media: ", "LOCAL"), "Cancelled.")
    entries = profiles(run("list", "ostypes"), arm)
    need(entries, "No compatible OS profiles advertised by this CLI.")
    aliases = {"Linux Mint": "Ubuntu", "Pop!_OS": "Ubuntu", "MX Linux": "Debian",
               "Raspberry Pi OS": "Debian", "Kali": "Debian", "AlmaLinux": "RedHat",
               "Rocky": "RedHat", "Oracle Linux": "Oracle", "openSUSE": "OpenSUSE",
               "DragonFly": "Other", "Arch": "ArchLinux"}
    match = aliases.get(wanted, wanted).replace(" ", "").lower()
    def rank(item):
        key, desc = item
        base = re.sub(r"_(?:arm)?64$", "", key.lower())
        return (base != match, not base.startswith(match), wanted.lower() not in desc.lower(),
                not key.endswith("64"))
    entries.sort(key=rank)
    print("Confirm the profile fits the media. Include all other profiles only if needed.")
    shortlist = [item for item in entries if not rank(item)[1] or not rank(item)[2]][:8]
    if shortlist:
        labels = [f"{i} {d}" for i, d in shortlist] + ["Show all profiles"]
        index = choose("OS profile", labels, default="1")
        if index < len(shortlist):
            return shortlist[index][0], wanted, source
    return entries[choose("OS profile", [f"{i} {d}" for i, d in entries])][0], wanted, source


def password_prompt(label):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            while True:
                secret = getpass.getpass(label + " (12+ characters): ")
                need(secret, "Cancelled.")
                if len(secret) >= 12 and secret.isprintable() and secret == getpass.getpass("Repeat " + label + ": "):
                    return secret
                print("Check length and matching entries. Enter cancels.")
        except getpass.GetPassWarning:
            raise ValueError("Password hiding unavailable. Use a private terminal.") from None


def unattended(args, password, admin):
    # VBoxManage accepts only one reliable password stream on stdin.
    with tempfile.TemporaryDirectory() as private:
        path = Path(private) / "admin"
        with path.open("x", encoding="utf-8") as out:
            out.write(admin)
        command = [*args, "--admin-password-file=" + str(path)]
        run(*command, "--dry-run", secret=password + "\n")
        if confirm("Preview passed. Type INSTALL to install and boot headless: ", "INSTALL"):
            run(*command, "--start-vm=headless", secret=password + "\n", timeout=600)
            print("Installer launched. Verify guest readiness separately.")
        else:
            print("Blank VM retained. No installation started.")
            return False
    return True


def hashed(path, algorithm="sha256"):
    result = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for chunk in hash_blocks(stream):
            result.update(chunk)
    return result.hexdigest()


def trusted(path):
    meta = path.lstat()
    return not stat.S_ISLNK(meta.st_mode) and not getattr(meta, "st_file_attributes", 0) & 1024


def owned_root():
    ROOT.mkdir(mode=0o700, exist_ok=True)
    need(trusted(ROOT) and ROOT.resolve() == ROOT and ROOT.is_dir(), "Unsafe managed directory.")
    if os.name != "nt":
        need(ROOT.stat().st_uid == os.getuid() and not ROOT.stat().st_mode & 0o077, "Require private VM directory.")


def field(label, default, valid, error, normalize=str.strip):
    while True:
        value = input(f"{label} [{default}]: ").strip()
        if value in ("B", "M"):
            raise nav.Jump(nav.PARENT if value.upper() == "B" else nav.MAIN)
        value = normalize(value or default)
        if value and value.isprintable() and valid(value):
            return value
        print(error, "Try again, B for back or M for main menu.")


def create(job=None):
    draft = job.row["draft"] if job else {}

    def save(stage, **values):
        if job:
            job.update(stage, **values)

    def setting(key, label, default, valid, error):
        value = field(label, draft.get(key, default), valid, error)
        save(label, **{key: value})
        return value

    def allocation(key, label, default, low, high):
        return int(setting(key, label, str(default),
                           lambda v: v.isascii() and v.isdecimal() and len(v) <= 9 and low <= int(v) <= high,
                           f"Enter a whole number from {low} to {high}."))


    version = run("--version").strip()
    need(re.match(r"^7\.[2-9]\.", version), "Provisioning uses the VirtualBox 7.2 CLI.")
    arm = platform.machine().lower() in ("arm64", "aarch64")
    import install_media
    print("B returns to the host menu, M to main at editable fields. Ctrl+C saves progress and exits.")
    osid, wanted = draft.get("profile"), draft.get("distribution")
    saved = (osid and any(wanted in family for family in FAMILIES.values()) and
             osid in dict(profiles(run("list", "ostypes"), arm)))
    if saved and choose("Resume setup", [f"Continue {wanted} {osid}", "Choose another profile"], default="1") == 0:
        source = None
        if not draft.get("medium") and draft.get("directory"):
            if choose("Installation source", ["Refresh publisher versions", "Use local media"], default="1") == 0:
                source = install_media.discover(wanted, arm)
    else:
        draft.clear()
        osid, wanted, source = profile(arm)
    save("Profile selected", profile=osid, distribution=wanted)
    if draft.get("medium"):
        print("Review saved settings with Enter or type replacements. Media and power state will be checked again.")
    if source:
        choices = ["Download and verify only"]
        if not arm:
            choices.insert(0, "Download and continue with unattended VM creation")
        if choices[choose("Next step", choices, default="1")] == "Download and verify only":
            install_media.download(*source, job=job)
            print("No VM created.")
            return
    suggested = re.sub("[^a-z0-9]", "", wanted.lower()) + "-vm"
    registered = {n.casefold() for n in machines().values()}
    name = setting("name", "New VM name", suggested,
                   lambda v: re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,47}", v) and
                   v.casefold() not in registered and not os.path.lexists(ROOT / v),
                   "Choose an unused name starting with a letter, using letters, digits or hyphens.")
    modes = ["Clone an existing bootable VDI", "Create blank disk with a self-installing ISO"]
    if not arm:
        modes.append("Create blank disk with VirtualBox unattended ISO installation")
    if source:
        need(not arm, "Automatic unattended installation requires x86. Use a prepared Arm ISO or VDI.")
        print("Using VirtualBox unattended installation. Unsupported installers require prepared local media.")
        method = 2
        save("Downloading ISO", method=method)
        medium = install_media.download(*source, job=job)
        digest = source[1] or hashed(medium)
    else:
        previous = draft.get("method")
        if previous in [str(i) for i in range(len(modes))] and draft.get("medium"):
            method = choose("Headless provisioning method", modes, default=str(int(previous)+1))
        else:
            method = choose("Headless provisioning method", modes)
        save("Select media", method=method)
        suffix = ".vdi" if method == 0 else ".iso"
        def valid_path(value):
            path = Path(value)
            return path.is_absolute() and path.suffix.lower() == suffix and path.is_file() and trusted(path)
        while True:
            medium = Path(field("Absolute media path", draft.get("medium", ""), valid_path,
                                "Choose an existing trusted " + suffix + " file.",
                                lambda v: str(Path(v.strip('"')).expanduser())))
            saved_hash = draft.get("digest", "") if draft.get("medium") == str(medium) else ""
            save("Check media", medium=medium, digest=saved_hash)
            if saved_hash:
                print("Rechecking saved media against the previous digest.")
                digest = saved_hash
            else:
                digest = input("Expected SHA-256 (Enter to display for review): ").strip().lower()
                while digest and not re.fullmatch("[a-f0-9]{64}", digest):
                    if digest in ("b", "m"):
                        raise nav.Jump(nav.PARENT if digest == "b" else nav.MAIN)
                    digest = input("Enter 64 hex digits, Enter for review, B or M: ").strip().lower()
            actual = hashed(medium, "sha512") if len(digest) == 128 else hashed(medium)
            print("Media digest", actual)
            if not digest or digest == actual:
                digest = actual
                break
            print("Media checksum mismatch. Select another file or leave with B or M.")
    save("Media checked", medium=medium, digest=digest, method=method)
    if method == 2:
        detect_installer(medium, osid)
        print("ISO detection completed. Verify support before creating files.")
    defaults = (2, 4096, 64)
    if wanted.startswith("Windows"):
        defaults = (2, 8192, 100)
    elif wanted in ("Debian", "Arch", "FreeBSD", "OpenBSD", "NetBSD", "DragonFly"):
        defaults = (2, 2048, 32)
    cores, memory, capacity = defaults
    cores = min(cores, os.cpu_count() or 1)
    cpu = allocation("cpu", "vCPUs", cores, 1, os.cpu_count() or 1)
    ram = allocation("ram", "Memory MiB", memory, 512, 1048576)
    size = allocation("disk", "Dynamic VDI size GiB", capacity, 8, 2048) if method else 0
    uid = str(uuid.uuid4())
    folder = ROOT / name
    disk = folder / "system.vdi"
    need(not os.path.lexists(folder), "VM directory already exists.")
    print("New VM", uid, osid, folder, cpu, "vCPUs", ram, "MiB", size or "clone", "GiB")
    print("No inbound forwarding. Installer media may retain credentials. Use a unique temporary password.")
    if source or draft.get("directory"):
        print("Network installers need outbound access. NAT enables downloads without inbound forwarding.")
    network = "nat" if confirm("Type NAT to allow outbound networking, Enter for disconnected: ", "NAT") else "none"
    if (source or draft.get("directory")) and network == "none":
        need(confirm("Network installs may fail. Type OFFLINE for self-contained media: ", "OFFLINE"), "Cancelled.")
    login = password = None
    if method == 2:
        import sys
        need(sys.stdin.isatty(), "Use an interactive terminal for secret input.")
        hostname = field("Guest hostname", draft.get("hostname", name.lower() + ".localdomain"),
                         lambda v: len(v) <= 253 and all(re.fullmatch(
                             r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", part)
                             for part in v.split(".")), "Invalid hostname.",
                         lambda v: v if "." in v else v + ".localdomain")
        save("Hostname", hostname=hostname)
        login = setting("login", "New guest login", "vmuser",
                        lambda v: re.fullmatch("[a-z][a-z0-9_-]{0,30}", v) and v not in ("root", "administrator"),
                        "Choose a non-administrator guest login.")
        save("Awaiting credentials")
        print("A temporary administrator password file is removed after setup. Use a private temp folder.")
        print("Use distinct temporary passwords. Installer files may retain them. Rotate after setup.")
        password = password_prompt("Guest password")
        admin = password_prompt("Administrator / root password")
        while password == admin:
            print("Passwords must differ. Re-enter only the administrator password. Enter pauses setup.")
            admin = password_prompt("Administrator / root password")
        save("Awaiting creation approval")
        print("Guest", hostname, login, "network", network, "ISO", medium)
    need(confirm("Confirm media, resources and new files. Type CREATE " + name + ": ", "CREATE " + name), "Cancelled.")
    owned_root()
    need(not os.path.lexists(folder), "Path changed.")
    print("Provisioning", uid, "If interrupted, inspect inventory before retrying.")
    save("Registration attempted - inspect before retry", uuid=uid)
    run("createvm", "--name", name, "--uuid", uid, "--ostype", osid,
        "--platform-architecture", "arm" if arm else "x86", "--basefolder", ROOT, "--register")
    cfg = Path(info(uid)["CfgFile"])
    need(cfg.parent.resolve() == folder and trusted(folder), "Unexpected configuration folder.")
    with (folder / ".agentic-vm").open("x", encoding="ascii") as marker:
        marker.write(uid)
    save("Registered - configuring VM")
    options = ["--cpus", cpu, "--memory", ram, "--nic1", network,
               "--graphicscontroller", "vboxsvga" if osid.startswith("Windows") and not arm else "vmsvga"]
    if not arm:
        options += ["--ioapic", "on"]
    if arm or osid.startswith("Windows11"):
        options += ["--firmware", "efi"]
    if osid.startswith("Windows11") and not arm:
        options += ["--tpm-type", "2.0"]
    run("modifyvm", uid, *options)
    save("Preparing storage")
    run("storagectl", uid, "--name", "SATA", "--add", "sata", "--controller", "IntelAhci", "--portcount", "2")
    if method:
        run("createmedium", "disk", "--filename", disk, "--size", size*1024, "--format", "VDI")
    else:
        run("clonemedium", "disk", medium, disk, "--format", "VDI", timeout=7200)
    run("storageattach", uid, "--storagectl", "SATA", "--port", "0", "--device", "0", "--type", "hdd", "--medium", disk)
    if method:
        run("storageattach", uid, "--storagectl", "SATA", "--port", "1", "--device", "0",
            "--type", "dvddrive", "--medium", medium if method == 1 else "emptydrive")
    if method == 2:
        args = ["unattended", "install", uid, "--iso=" + str(medium), "--user=" + login,
                "--user-password-file=stdin", "--hostname=" + hostname]
        save("Unattended preview and launch")
        if not unattended(args, password, admin):
            raise nav.Jump(nav.PARENT)
        save("Installer launched - guest readiness unverified")
        return
    print("Created", uid, "Verify the guest after installation. No GUI will open.")
    if confirm("Type BOOT to proceed to a headless start: ", "BOOT"):
        power(uid, True)


def payload(folder, uid):
    need(trusted(folder) and folder.is_dir() and folder.resolve() == folder, "Linked VM directory.")
    files = {}
    for item in folder.rglob("*"):
        need(trusted(item) and not os.path.ismount(item), "Links and nested mounts are unsupported.")
        if item.is_dir():
            continue
        need(item.is_file() and item.stat().st_nlink == 1, "Special or shared file detected.")
        files[item.relative_to(folder).as_posix()] = item
    configs = [p for p in files.values() if p.suffix.lower() == ".vbox"]
    need(len(configs) == 1 and configs[0].parent == folder, "Require a single dedicated VM directory.")
    machine = ET.parse(configs[0]).find("{*}Machine")
    need(machine is not None and machine.get("uuid", "").strip("{}").lower() == uid
         and machine.find(".//{*}Snapshot") is None and not machine.get("currentSnapshot"),
         "UUID mismatch or snapshots detected.")
    disks = machine.findall("{*}MediaRegistry/{*}HardDisks/{*}HardDisk")
    attached = machine.findall("{*}Hardware//{*}AttachedDevice[@type='HardDisk']/{*}Image")
    need(disks and len(disks) == len(attached) and
         {d.get("uuid") for d in disks} == {i.get("uuid") for i in attached}, "Unresolved disk chain.")
    for disk in disks:
        path = folder / disk.get("location", "")
        need(path.parent == folder and path.suffix.lower() == ".vdi" and path.name in files
             and disk.get("type", "normal").lower() == "normal" and disk.find("{*}HardDisk") is None,
             "Only ordinary, directly attached local VDI files are supported.")
    return files


def archive_path():
    path = Path(input("Absolute path to trusted portable .zip backup: ").strip()).expanduser()
    need(path.is_absolute() and path.suffix.lower() == ".zip" and path.is_file()
         and trusted(path), "Invalid backup.")
    return path


@activity("Comparing ZIP with source files")
def compare(archive, folder, uid):
    need(folder not in archive.resolve().parents, "Move backup outside the VM directory.")
    files = payload(folder, uid)
    with zipfile.ZipFile(archive) as z:
        need(len(z.namelist()) == len(files) and set(z.namelist()) == set(files),
             "File list changed. Make a fresh backup.")
        for name, item in files.items():
            content = hashlib.sha256()
            with z.open(name) as f:
                for chunk in iter(lambda: f.read(4*1024*1024), b""):
                    content.update(chunk)
            need(content.hexdigest() == hashed(item), "Content changed. Make a fresh backup.")


def backup(uid, data):
    need(data["VMState"] == "poweroff", "Schedule graceful shutdown before a cold backup.")
    folder = Path(data["CfgFile"]).parent
    files = payload(folder, uid)
    dest = Path(input("Existing private backup directory on separate storage: ").strip()).expanduser()
    need(dest.is_absolute() and dest.is_dir() and dest.resolve() == dest and folder != dest
         and folder not in dest.parents and dest.stat().st_dev != folder.stat().st_dev,
         "Use a different mounted filesystem.")
    size = sum(p.stat().st_size for p in files.values())
    need(shutil.disk_usage(dest).free > size + GIB, "Insufficient space.")
    print("Offline ZIP64, unencrypted. Excludes external media and shared folders.", folder, dest, size, "bytes")
    need(confirm("Type BACKUP " + uid + ": ", "BACKUP " + uid), "Cancelled.")
    need(info(uid)["VMState"] == "poweroff", "State changed.")
    target = dest / ("VirtualBox-" + uid + "-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    target.mkdir(mode=0o700)
    partial = target / "vm.zip.partial"
    with activity("Writing ZIP backup"), zipfile.ZipFile(partial, "x", allowZip64=True) as z:
        for name, item in files.items():
            z.write(item, name)
    compare(partial, folder, uid)
    need(info(uid)["VMState"] == "poweroff", "Guest started during backup.")
    with (target / "SHA256SUMS").open("x") as f:
        f.write(hashed(partial) + "  vm.zip\n")
    partial.rename(target / "vm.zip")
    print("Verified", target / "vm.zip")


def check_sum(path):
    need(path.with_name("SHA256SUMS").read_text().strip() == hashed(path) + "  vm.zip", "Bad SHA-256.")


def rehearse():
    path = archive_path()
    check_sum(path)
    base = Path.home() / "Agentic-Rehearsals"
    with zipfile.ZipFile(path) as z:
        items = z.infolist()
        names = set()
        for item in items:
            parts = item.filename.split("/")
            need(all(part not in ("", ".", "..") and not part.endswith((".", " "))
                     and not re.search(r'[\\:\x00-\x1f]', part) and not re.fullmatch(r"(?i)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", part)
                     for part in parts) and item.filename.casefold() not in names
                 and not stat.S_ISLNK(item.external_attr >> 16), "Unsafe backup path.")
            names.add(item.filename.casefold())
        total = sum(i.file_size for i in items)
        print("New offline rehearsal in", base, total, "bytes. No guest registration.")
        need(shutil.disk_usage(Path.home()).free > total + 2*GIB, "Insufficient capacity.")
        need(confirm("Type EXTRACT to create a new rehearsal copy: ", "EXTRACT"), "Cancelled.")
        base.mkdir(mode=0o700, exist_ok=True)
        need(trusted(base) and base.resolve() == base, "Unsafe rehearsal directory.")
        stage = Path(tempfile.mkdtemp(dir=str(base), suffix=".partial"))
        with activity("Extracting ZIP rehearsal copy"):
            for item in items:
                dest = stage / item.filename
                dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with z.open(item) as src, dest.open("xb") as out:
                    shutil.copyfileobj(src, out, length=1024**2)
        configs = list(stage.glob("*.vbox"))
        need(len(configs) == 1, "Configuration missing.")
        vm = ET.parse(configs[0]).find("{*}Machine")
        need(vm is not None, "Invalid settings.")
        uid = str(uuid.UUID(vm.get("uuid", "")))
        compare(path, stage, uid)
        final = stage.with_suffix("")
        need(not os.path.lexists(final), "Unexpected path collision.")
        stage.rename(final)
        print("Offline comparison passed", final, uid, "Test on a separate disconnected host.")


def managed(folder, uid):
    need(folder.parent == ROOT and folder.resolve() == folder and trusted(folder), "Not a managed directory.")
    files = payload(folder, uid)
    need(".agentic-vm" in files and files[".agentic-vm"].read_text() == uid,
         "Retirement only supports VMs created here.")
    return files


def retire():
    action = choose("Retirement action", ["Delete registration only (retain files)",
                                          "Destroy registration and quarantine files",
                                          "Purge a quarantined directory permanently",
                                          "Recover a retained or quarantined registration"])
    need(ROOT.is_dir() and ROOT.resolve() == ROOT, "No managed VM root.")
    if action < 2:
        uid, data = pick()
        need(data["VMState"] == "poweroff", "Require powered-off VM.")
        folder = Path(data["CfgFile"]).parent
    else:
        folders = sorted(p for p in ROOT.iterdir() if trusted(p) and p.is_dir() and
                         (p / ".agentic-vm").is_file() and (action == 3 or p.name.startswith(".retired-")))
        folder = folders[choose("Retained folder", [ascii(p.name) for p in folders])]
        marker = folder / ".agentic-vm"
        need(trusted(marker) and marker.stat().st_size <= 64, "Invalid marker.")
        uid = str(uuid.UUID(marker.read_text()))
        need(uid not in machines(), "Already registered.")
    managed(folder, uid)
    need(not (Path("/etc/systemd/system") / ("vbox-debian-" + uid + ".service")).exists(),
         "A Debian boot service exists. Review and retire the service before unregistering.")
    print("Target", uid, folder)
    if action == 3:
        need(confirm("Type REGISTER " + uid + " to register without booting: ", "REGISTER " + uid), "Cancelled.")
        if folder.name.startswith(".retired-"):
            restored = ROOT / next(folder.glob("*.vbox")).stem
            need(not os.path.lexists(restored), "Original path occupied.")
            folder.rename(restored)
            folder = restored
        run("registervm", next(folder.glob("*.vbox")))
        need(uid in machines(), "Registration unverified.")
        return
    path = archive_path()
    check_sum(path)
    compare(path, folder, uid)
    need(path.stat().st_dev != folder.stat().st_dev, "Backup must be on separate storage.")
    action_name = ("UNREGISTER", "DESTROY", "PURGE")[action]
    print("Unregister keeps files. Destroy moves them to quarantine. Purge is irreversible.")
    print("Confirm tested restore, exclusive ownership, no autostart, no other registrations or shared media.")
    need(confirm("Type RESTORE TESTED to proceed: ", "RESTORE TESTED"), "Cancelled.")
    need(confirm("Type " + action_name + " " + uid + ": ", action_name + " " + uid), "Cancelled.")
    if action < 2:
        current = info(uid)
        need(current["VMState"] == "poweroff" and Path(current["CfgFile"]).parent == folder, "Target changed.")
        retired = ROOT / (".retired-" + uid)
        need(not os.path.lexists(retired), "Quarantine collision.")
        run("unregistervm", uid)
        need(uid not in machines(), "Still registered.")
        if action == 1:
            managed(folder, uid)
            folder.rename(retired)
            print("Retained", retired)
    else:
        need(folder == ROOT / (".retired-" + uid) and uid not in machines(), "Unsafe purge target.")
        compare(path, folder, uid)
        files = managed(folder, uid)
        need(not any(str(folder) in run("showvminfo", key, "--machinereadable") for key in machines()),
             "A registered VM references the quarantine.")
        directories = sorted((p for p in folder.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True)
        for item in files.values():
            item.unlink()
        for item in directories:
            item.rmdir()
        folder.rmdir()
        print("Quarantine removed. Separate backup retained.")
