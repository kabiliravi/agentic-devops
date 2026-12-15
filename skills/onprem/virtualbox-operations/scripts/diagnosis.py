"""Read-only, standard library probe. Can run over SSH on an authorized endpoint."""
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path


def vbox():
    paths = [shutil.which("VBoxManage")]
    if platform.system() == "Darwin":
        paths.append("/Applications/VirtualBox.app/Contents/MacOS/VBoxManage")
    elif platform.system() == "FreeBSD":
        paths.append("/usr/local/bin/VBoxManage")
    elif platform.system() == "NetBSD":
        paths.append("/usr/pkg/bin/VBoxManage")
    elif os.name == "nt":
        paths.append(str(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) /
                         "Oracle/VirtualBox/VBoxManage.exe"))
    return next((p for p in paths if p and Path(p).is_file()), None)


def inspect(role):
    report = {"Role": role, "System": platform.system(), "Architecture": platform.machine(),
              "Python": platform.python_version(), "CPUs": os.cpu_count(), "Findings": []}
    issues = report["Findings"]
    home = Path.home()
    space = shutil.disk_usage(home)
    report["Home free GiB"] = round(space.free / 2**30, 1)
    if space.free < max(2**30, space.total // 20):
        issues.append("Low free space. Check storage before backup or provisioning.")
    if sys.version_info < (3, 8):
        issues.append("Python 3.8 or newer required.")
    if role == "host":
        if platform.system() == "Linux":
            try:
                release = Path("/etc/os-release").read_text(encoding="utf-8", errors="replace")
                distro = re.search(r'^ID=["\']?([a-z0-9._-]+)', release, re.M)
                if distro:
                    report["Distribution"] = distro.group(1)
            except OSError:
                pass
        tool = vbox()
        if not tool:
            if platform.system() == "NetBSD":
                issues.append("No verified native NetBSD host package. Use menu 4 with a compatible Unix host.")
            issues.append("No local VBoxManage. Use a supported host or connect from the client role.")
        else:
            def output(*args):
                return subprocess.check_output([tool, *args], stderr=subprocess.DEVNULL,
                                               timeout=12, text=True, errors="replace")
            try:
                report["VirtualBox"] = output("--version").strip()
                known = set(re.findall(r"\{([0-9a-fA-F-]{36})\}", output("list", "vms")))
                active = set(re.findall(r"\{([0-9a-fA-F-]{36})\}", output("list", "runningvms")))
                report["Registered under this account"] = len(known)
                report["Running UUIDs"] = sorted(active)
                if not known:
                    issues.append("No registrations here. Check VM owner or use Create.")
                elif not active:
                    issues.append("No running guests. Inspect state before starting.")
            except (OSError, subprocess.SubprocessError):
                issues.append("VirtualBox inventory unavailable. Check installation, account and host driver.")
        param = Path("/sys/module/kvm/parameters/enable_virt_at_load")
        if param.is_file():
            report["KVM reserve on load"] = param.read_text().strip()
            if report["KVM reserve on load"] in ("Y", "1"):
                issues.append("KVM may reserve virtualization. Use the Debian audit before any change.")
    elif role == "guest":
        if hasattr(os, "getloadavg"):
            report["Load 1m"] = round(os.getloadavg()[0], 2)
        start = time.monotonic()
        for _ in range(3):
            subprocess.run([sys.executable, "-I", "-B", "-c", "pass"], check=True, timeout=10)
        report["3 Python launches ms"] = int((time.monotonic() - start) * 1000)
        for port in (22, 10000, 80, 443, 5432, 3306):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1):
                    report[str(port)] = "listening locally"
            except OSError:
                report[str(port)] = "no local response"
        if report["22"] != "listening locally":
            issues.append("No loopback SSH on 22. Confirm the intended bind address and port.")
    else:
        for client in ("ssh", "psql", "mysql"):
            report[client] = "found" if shutil.which(client) else "unavailable"
        if not shutil.which("ssh"):
            issues.append("Install an OpenSSH client to use remote checks.")
    return report


def display(report):
    from console_ui import say as print
    for key, value in report.items():
        if key != "Findings":
            print(key, "=", ascii(value), kind="info" if key == "Role" else None)
    for issue in report["Findings"]:
        print("Review", ascii(issue))


if __name__ == "__main__":
    print(json.dumps(inspect(sys.argv[1])))
