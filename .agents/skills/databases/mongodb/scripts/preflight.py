"""Read-only command discovery. Never execute arbitrary executable names."""
import platform
import shutil
import socket
import sys
from pathlib import Path

REQUIRED = ['python3' if platform.system() == 'Linux' else 'python']
OPTIONAL = ['mongod', 'mongosh']
CLUSTER = False


def discover():
    print("Local host", socket.gethostname(), platform.system(), platform.release(), platform.machine())
    print("Python", platform.python_version())
    missing = []
    if sys.version_info < (3, 10):
        missing.append("Python 3.10+")
    for group, commands in (("Required", REQUIRED), ("Optional", OPTIONAL),
                            ("Package manager", ["winget", "brew", "apt-get", "dnf", "zypper", "apk"])):
        for name in commands:
            path = shutil.which(name) or (sys.executable if name in ("python", "python3") else None)
            print(group, name, path or "missing on PATH")
            if not path and group == "Required":
                missing.append(name)
    if not REQUIRED:
        print("No required executables declared. Review dependencies before use.")
    if CLUSTER:
        print("Local inventory only. Check each host by role. Cluster readiness unknown.")
    return missing

# Only reviewed, non-mutating probes. User-supplied executable names are lookup-only.
VERSION_ARGS = {
    "java": "-version", "javac": "-version", "jar": "--version",
    "python3": "--version", "mongod": "--version", "mongosh": "--version", "python": "--version", "git": "--version",
    "mysql": "--version", "mysqld": "--version", "mysqladmin": "--version",
    "psql": "--version", "postgres": "--version", "docker": "--version",
}


def versions():
    import re
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        for tool in REQUIRED + OPTIONAL:
            path = shutil.which(tool)
            if not path:
                print(tool, "missing on PATH")
                continue
            if tool not in VERSION_ARGS or path.lower().endswith((".bat", ".cmd")):
                print(tool, "present, version requires manual review")
                continue
            try:
                result = subprocess.run([str(Path(path).absolute()), VERSION_ARGS[tool]],
                                        cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, timeout=10, check=True)
                match = re.search(rb"\b\d+(?:\.\d+){1,4}\b", result.stdout)
                print(tool, match[0].decode() if match else "version unknown")
            except (OSError, subprocess.SubprocessError):
                print(tool, "version unknown, check executable and permissions")
# Windows development host adapter
import ctypes
import re
import subprocess
import time


def probe(args):
    result = subprocess.run(args, capture_output=True, timeout=12)
    return result.returncode, result.stdout.decode(errors="replace")


def inspect_host():
    if platform.system() == "Linux":
        from linux_mongo import inventory
        return inventory()
    if platform.system() != "Windows":
        raise ValueError("Choose a Windows or Linux host.")
    code, info = probe(["sc.exe", "qc", "MongoDB"])
    if code not in (0, 1060):
        raise ValueError("Unknown service state. Check service query permissions.")
    match = re.search(r'([A-Za-z]:\\[^"\r\n]*?mongod\.exe)', info, re.I)
    if not code and not match:
        raise ValueError("Review nonstandard MongoDB service manually.")
    candidates = list(Path("C:/Program Files/MongoDB/Server").glob("*/bin/mongod.exe"))
    binary = match[1] if match else shutil.which("mongod") or next(map(str, candidates), None)
    shell = shutil.which("mongosh") or shutil.which("mongo")
    if binary and not shell:
        legacy = Path(binary).with_name("mongo.exe")
        if legacy.is_file():
            shell = str(legacy)
    running = False
    if not code:
        status, state = probe(["sc.exe", "query", "MongoDB"])
        print(state.strip())
        if status:
            raise ValueError("Cannot inspect service.")
        running = "RUNNING" in state
    print("Server", binary, "Shell", shell, "WinGet", shutil.which("winget"))
    if match:
        print("Review configuration with sc.exe qc MongoDB before starting.")
    if binary and Path(binary).is_file():
        print(probe([binary, "--version"])[1].splitlines()[:1])
    with socket.socket() as sock:
        sock.settimeout(2)
        occupied = sock.connect_ex(("127.0.0.1", 27017)) == 0
    healthy = False
    if occupied and shell:
        healthy = probe([shell, "--norc", "--quiet", "--host", "127.0.0.1",
                         "--port", "27017", "--eval", "quit(db.adminCommand({ping:1}).ok===1?0:1)"])[0] == 0
    print("127.0.0.1:27017", "ping passed" if healthy else "unverified" if occupied else "closed")
    if healthy and not running:
        print('MongoDB responds but the MongoDB service is not running. Check the listener before starting another server.')
        print('PowerShell: Get-NetTCPConnection -LocalPort 27017 -State Listen | Select-Object LocalAddress,OwningProcess')
    return binary, shell, running, occupied, healthy, code == 0


def proposal(state):
    binary, shell, running, occupied, healthy, registered = state
    if healthy:
        print("Reuse the responding server after checking its identity and version.")
        return []
    if occupied or running:
        if not shell and occupied:
            package = "MongoDB.Shell"
        else:
            raise ValueError("Inspect listener, configuration and logs before retrying.")
    elif registered:
        if not Path(binary).is_file():
            raise ValueError("Repair the registered installation using its original MSI.")
        return ["sc.exe", "start", "MongoDB"]
    elif binary:
        raise ValueError("Existing standalone server. Review its data path and start it manually.")
    else:
        package = "MongoDB.Server"
    if not shutil.which("winget") or platform.machine().lower() not in ("amd64", "x86_64"):
        raise ValueError("Requires WinGet and Windows x64. Check vendor OS support.")
    return ["winget", "install", "--exact", "--id", package, "--source", "winget", "--interactive"]


def setup(ui):
    state = inspect_host()
    if ui.data.get("pending"):
        print("Previous change pending. Check service, installer and port before retry.")
        if state[4] or input("Type REVIEWED after reconciling the previous operation: ") == "REVIEWED":
            ui.remember("pending", False)
        return
    if platform.system() == "Linux":
        from linux_mongo import setup as linux_setup
        return linux_setup(ui, state)
    cmd = proposal(state)
    if not cmd:
        return
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise ValueError("Reopen on the intended host as administrator.")
    if cmd[0] == "winget":
        if subprocess.run(["winget", "show", *cmd[2:-1]]).returncode:
            raise ValueError("Package metadata unavailable.")
    print(socket.gethostname(), subprocess.list2cmdline(cmd))
    print("Machine change. Server may start and write data. Verify OS support, loopback binding,")
    print("backup and original service state. Stop new service or uninstall new package to undo.")
    if input("Development only. Type APPLY to proceed: ") != "APPLY":
        return
    if inspect_host() != state:
        raise ValueError("Host changed. Review again.")
    ui.remember("pending", True)
    result = subprocess.run(cmd)
    for _ in range(6):
        if inspect_host()[4] and not result.returncode:
            ui.remember("pending", False)
            print("Verified. Check installed version and service identity.")
            return
        if result.returncode:
            break
        time.sleep(1)
    print("Pending. Check installer and service. Refresh PATH and install mongosh if needed.")
