"""Local host only. Never echo arbitrary daemon output."""
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path


def run(*args, write=False, timeout=20):
    print("$", *args)
    try:
        result = subprocess.run(args, timeout=600 if write else timeout,
                                env=dict(os.environ, LC_ALL="C"),
                                stdout=None if write else subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace")
        return result.returncode, result.stdout or ""
    except (OSError, subprocess.TimeoutExpired):
        return -1, ""


def distro():
    try:
        return platform.freedesktop_os_release()["ID"]
    except (OSError, KeyError):
        return "unknown"


def service():
    if platform.system() != "Linux" or not shutil.which("systemctl"):
        return "unknown"
    _, out = run("systemctl", "show", "docker.service", "-p", "LoadState", "-p", "ActiveState")
    if "LoadState=not-found" in out:
        return "missing"
    if "LoadState=loaded" in out:
        for state in ("active", "inactive", "failed"):
            if "ActiveState=" + state in out:
                return state
    return "unknown"


def daemon_path():
    return shutil.which("dockerd") or next((path for path in
        ("/usr/sbin/dockerd", "/usr/bin/dockerd", "/usr/local/bin/dockerd")
        if Path(path).is_file()), None)


def discover():
    print("Target", platform.node(), platform.system(), platform.machine(), distro())
    print("Privileges", "root" if getattr(os, "geteuid", lambda: -1)() == 0 else "non-root or unknown")
    print("Docker service", service())
    for tool in ("apt-get", "sudo"):
        print(tool, shutil.which(tool) or "absent from PATH")
    if platform.system() == "Linux":
        print("Docker daemon", daemon_path() or "binary not located")
    cli = shutil.which("docker")
    if cli:
        print("Docker CLI", cli)
        return cli
    print("Docker CLI missing from PATH (exit 127). Check the actual build account.")
    for path in ("/usr/bin/docker", "/usr/local/bin/docker", "/snap/bin/docker",
                 "/opt/homebrew/bin/docker", r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"):
        if Path(path).is_file():
            print("Found outside PATH. Repair PATH and reopen the session.", path)
            return "outside"
    return None


def verify(cli, client_only=False):
    if not cli or cli == "outside":
        return False
    code, out = run(cli, "--version")
    match = re.search(r"Docker version ([0-9.]+)", out)
    if code or not match:
        print("Unrecognized or unusable Docker CLI. Check executable and permissions.")
        return False
    print("Client", match[1])
    if client_only:
        print("DOCKER_CLI_OK. Use T under the Jenkins service identity to verify Engine access.")
        return True
    if platform.system() not in ("Linux", "Windows") or any(os.getenv(k) for k in ("DOCKER_HOST", "DOCKER_CONTEXT")):
        print("Skipping daemon probe. Requires a supported local endpoint without overrides.")
        return False
    code, context = run(cli, "context", "show")
    if code or context.strip() != "default":
        print("Unknown or custom context. Verify the selected endpoint separately.")
        return False
    endpoint = "npipe:////./pipe/docker_engine" if platform.system() == "Windows" else "unix:///var/run/docker.sock"
    code, out = run(cli, "--host", endpoint, "version",
                    "--format", "{{.Server.Version}}")
    if not code and re.fullmatch(r"[0-9][A-Za-z0-9.+~-]*", out.strip()):
        print("Local Engine", out.strip(), "DOCKER_OK")
        return True
    if "permission denied" in out.lower():
        print("Socket access denied. Choose A to check login and build accounts or review rootless Docker.")
    elif "too old" in out.lower() or "too new" in out.lower():
        print("Client and server API versions incompatible.")
    else:
        print("Local Engine unavailable or unknown. Check service, socket and daemon logs.")
    return False
