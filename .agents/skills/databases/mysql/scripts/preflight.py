"""Read-only command discovery. Never execute arbitrary executable names."""
import platform
import shutil
import socket
import sys
from pathlib import Path

REQUIRED = []
OPTIONAL = ['mysql','mysqld','mysqldump','mysqladmin', 'mysqlsh', 'mysqlrouter', 'ndb_mgm']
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
            path = shutil.which(name)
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
    "python": "--version", "python3": "--version", "git": "--version",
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
