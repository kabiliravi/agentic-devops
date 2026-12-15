"""Role-aware dependency inventory. Fixed package names, no evaluation of user commands."""
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from backup_prompts import confirm
from diagnosis import vbox
import navigation as nav
from console_ui import say as print, ask as input, stage

HERE = Path(__file__).resolve().parent
DEB = {"bash": "bash", "curl": "curl", "ip": "iproute2", "ss": "iproute2",
       "fuser": "psmisc", "tar": "tar", "du": "coreutils", "lsblk": "util-linux",
       "findmnt": "util-linux", "runuser": "util-linux", "mount": "mount", "umount": "mount",
       "modinfo": "kmod", "modprobe": "kmod", "tune2fs": "e2fsprogs",
       "lsinitramfs": "initramfs-tools-core", "update-initramfs": "initramfs-tools",
       "journalctl": "systemd", "systemctl": "systemd", "systemd-analyze": "systemd",
       "iostat": "sysstat", "ps": "procps", "sudo": "sudo", "ssh-keygen": "openssh-client",
       "scp": "openssh-client", "ping": "iputils-ping", "timeout": "coreutils", "awk": "mawk",
       "grep": "grep", "sed": "sed", "getent": "libc-bin", "stat": "coreutils"}
CLIENT = ["ssh", "psql", "mysql"]
PACKAGES = {
    "apt-get": ["openssh-client", "postgresql-client", "default-mysql-client", "git", "virtualbox"],
    "dnf": ["openssh-clients", "postgresql", "mariadb", "git", "VirtualBox-7.2"],
    "zypper": ["openssh", "postgresql", "mariadb-client", "git", "virtualbox"],
    "apk": ["openssh-client", "postgresql-client", "mysql-client", "git", None],
    "pacman": ["openssh", "postgresql-libs", "mariadb-clients", "git", "virtualbox"],
    "brew": ["openssh", "libpq", "mysql-client", "git", "virtualbox"],
    "pkg": ["openssh-portable", "postgresql16-client", "mysql80-client", "git", "virtualbox-ose"],
    "pkgin": ["openssh", "postgresql16-client", "mysql80-client", "git", None],
    "pkg_add": ["openssh", "postgresql-client", "mariadb-client", "git", None],
}
PACKAGES["yum"] = PACKAGES["dnf"]
KEYS = CLIENT + ["git", "VBoxManage"]
SOURCES = {"ssh": "https://www.openssh.com/portable.html",
           "git": "https://git-scm.com/downloads", "psql": "https://www.postgresql.org/download/",
           "mysql": "https://dev.mysql.com/downloads/", "VBoxManage": "https://www.virtualbox.org/wiki/Downloads"}
HELP = {
    "ssh": "Choose the OpenSSH client, not the server. Use an existing trusted host key and login.",
    "git": "Install the Git command-line tools. Git is optional when using the packaged skill.",
    "psql": "Choose PostgreSQL command-line tools only. Add the bin folder containing psql to PATH. Use an existing service profile.",
    "mysql": "Choose the MySQL command-line client with login-path support, not the database server. Add its bin folder to PATH.",
    "VBoxManage": "Choose the host package matching your OS and CPU. Review driver, networking and reboot requirements with an administrator.",
}


def tools(role):
    names = ["git"]
    if role in ("guest", "client", None):
        names += CLIENT
    if role in ("host", None):
        names += ["VBoxManage"]
        if platform.system() == "Linux" and Path("/etc/debian_version").is_file():
            names += ["ssh", *DEB]
    return list(dict.fromkeys(names))


def refresh():
    extra = []
    if os.name == "nt":
        import winreg
        for hive, key in [(winreg.HKEY_CURRENT_USER, "Environment"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")]:
            try:
                with winreg.OpenKey(hive, key) as reg:
                    extra += os.path.expandvars(winreg.QueryValueEx(reg, "Path")[0]).split(";")
            except OSError:
                pass
    elif platform.system() == "Darwin":
        for prefix in ("/opt/homebrew", "/usr/local"):
            extra += [prefix + "/bin", prefix + "/opt/libpq/bin", prefix + "/opt/mysql-client/bin"]
    existing = os.environ.get("PATH", "").split(os.pathsep)
    os.environ["PATH"] = os.pathsep.join(existing + [p for p in extra if p and p not in existing and Path(p).is_dir()])


def locate(name):
    if name == "VBoxManage":
        return vbox()
    value = shutil.which(name)
    if platform.system() == "Darwin" and value == "/usr/bin/git":
        if subprocess.run(["/usr/bin/xcode-select", "-p"], capture_output=True).returncode:
            for prefix in ("/opt/homebrew", "/usr/local"):
                alt = Path(prefix) / "bin/git"
                if alt.is_file():
                    return str(alt)
            return None
    return value


def manager():
    choices = {"Darwin": ["brew"], "FreeBSD": ["pkg"], "NetBSD": ["pkgin"],
               "OpenBSD": ["pkg_add"], "Linux": ["apt-get", "dnf", "yum", "zypper", "pacman", "apk"]}
    return next((pkg for pkg in choices.get(platform.system(), []) if shutil.which(pkg)), None)


def plan(name):
    if os.name == "nt":
        shell = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
        if shell and name in ("git", "ssh", "VBoxManage"):
            return [shell, "-NoProfile", "-File", str(HERE / "windows-tools.ps1"), "-Tool", name]
        return []
    pkg = manager()
    if not pkg:
        return []
    package = DEB.get(name) if pkg == "apt-get" else None
    if name in KEYS:
        package = PACKAGES[pkg][KEYS.index(name)]
    if not package or name in ("systemctl", "journalctl", "systemd-analyze"):
        return []
    args = {"pkg_add": [], "apk": ["add"], "pacman": ["-S", "--needed"]}.get(pkg, ["install"])
    if pkg == "brew" and name == "VBoxManage":
        args = ["install", "--cask"]
    prefix = []
    if pkg != "brew" and os.geteuid() != 0:
        prefix = [shutil.which("sudo") or shutil.which("doas") or "sudo"]
    return prefix + [shutil.which(pkg), *args, package]


def setup(name):
    print(HELP.get(name, "Use the supported Debian package providing " + name + "."))
    print("Official guidance", SOURCES.get(name, "https://packages.debian.org/"))
    if name in ("journalctl", "systemctl", "systemd-analyze"):
        print("The Debian boot workflow needs a systemd host. Do not change the init system here.")
    command = plan(name)
    if command:
        if os.name == "nt":
            print({"git": "WinGet Git.Git", "ssh": "Windows optional capability OpenSSH.Client",
                   "VBoxManage": "WinGet Oracle.VirtualBox"}[name])
        print("Proposed local installation:", subprocess.list2cmdline(command))
        if name == "VBoxManage":
            print("Driver installation can interrupt host networking. Confirm a maintenance window and recovery console.")
        if confirm("Type INSTALL " + name + " to approve this package, Enter to skip: ", "INSTALL " + name):
            try:
                stage(1, 3, "Installing " + name + " (follow the installer prompts)")
                result = subprocess.run(command)
                if result.returncode:
                    print("Installer did not finish successfully. Review package availability and permissions.")
            except OSError:
                print("Package manager or elevation unavailable. Use an authorized administrator account.")
            stage(2, 3, "Checking installation")
            refresh()
            found = locate(name)
            if found:
                stage(3, 3, "Installation verified")
                print("Detected", found)
                return True
            print("Still unavailable. Review installer messages or reopen the launcher after a PATH change.")
    else:
        print("No safe automatic package mapping for this platform. Use the vendor source above.")
        if platform.system() == "Darwin":
            print("A supported Homebrew installation enables terminal package setup. See https://brew.sh/")
    print("If setup is unavailable or fails:")
    print("1. Use the official source above and match the machine OS and CPU.")
    print("2. Select only the client or approved host package. Follow the publisher's signature checks.")
    print("3. Install with your system administrator if required. Reopen this menu and select T to recheck.")
    if name in ("psql", "mysql"):
        print("Use client-only binaries. A database server is unnecessary for these checks.")
    return False


def ensure(name):
    if locate(name):
        return True
    print("Missing client", name)
    return setup(name)


def panel(role=None):
    names = tools(role)
    while True:
        refresh()
        print("\nLocal software on", platform.system(), platform.machine(), "| Python", platform.python_version())
        print("Choose only what you need. Database clients and Git are optional.")
        missing = []
        for name in names:
            path = locate(name)
            if not path:
                missing.append(name)
            if path:
                print("  OK", name, path)
            else:
                print(len(missing), name, "missing", icon="📦")
        if not missing:
            print("All listed tools were found.")
            return
        print("R Rescan tools", icon="🔄")
        print("0 Return", icon="🔙")
        reply = nav.read("Missing tool number for setup, R to rescan, Enter to return: ")
        if not reply or reply == "0":
            return
        if reply in {str(i) for i in range(1, len(missing)+1)}:
            setup(missing[int(reply)-1])
