"""Guided local Linux socket checks. Never accept command text or save identities."""
import os
from pathlib import Path
import platform
import re
import stat
import sys

from preflight import run, service, verify

SOCKET = "/var/run/docker.sock"
DOCKER = "/usr/bin/docker"
HOST = "unix://" + SOCKET


def account(name=None):
    import pwd
    try:
        entry = pwd.getpwuid(os.geteuid()) if name is None else pwd.getpwnam(name)
    except KeyError:
        print("Local account missing. Select the actual build agent and account.")
        return
    if not re.fullmatch("[a-zA-Z_][a-zA-Z0-9_.-]{0,63}", entry.pw_name):
        print("Unsupported local account name.")
        return
    return entry.pw_name


def member(name, gid):
    import pwd
    return gid in os.getgrouplist(name, pwd.getpwnam(name).pw_gid)


def unit():
    code, result = run("systemctl", "show", "jenkins.service", "-p", "User",
                       "-p", "ActiveState", "-p", "MainPID")
    fields = dict(line.split("=", 1) for line in result.splitlines() if "=" in line)
    user = fields.get("User", "")
    pid = fields.get("MainPID", "")
    if not code and re.fullmatch("[a-zA-Z_][a-zA-Z0-9_.-]{0,63}", user):
        return user, pid if fields.get("ActiveState") == "active" and pid.isdecimal() and int(pid) else ""
    return "", ""


def live_group(pid, gid):
    try:
        for line in Path("/proc", pid, "status").read_text().splitlines():
            if line.startswith("Groups:"):
                return str(gid) in line.split()[1:]
    except OSError:
        pass
    return None


def socket_group():
    import grp
    import pwd
    try:
        info = os.lstat(SOCKET)
        group = grp.getgrgid(info.st_gid).gr_name
        print("Socket", SOCKET, pwd.getpwuid(info.st_uid).pw_name, group, oct(stat.S_IMODE(info.st_mode)))
        if (stat.S_ISSOCK(info.st_mode) and info.st_uid == 0 and group == "docker"
                and stat.S_IMODE(info.st_mode) == 0o660):
            return info.st_gid
    except (KeyError, OSError):
        pass
    print("Expected a root:docker socket with mode 0660. Group changes disabled.")


def report():
    login = account()
    owner, pid = unit()
    gid = socket_group()
    print("Login", login, "| Jenkins service account", owner or "unknown", "| active PID", pid or "none")
    if gid is not None:
        print("Current session has docker group:", gid in os.getgroups())
        for name in dict.fromkeys([login, owner or account("jenkins")]):
            if name:
                print(name, "configured docker group:", member(name, gid))
        if pid:
            print("Running Jenkins supplementary docker group:", live_group(pid, gid))
    return login, owner, gid


def approve(ui, token, message):
    print("Target", platform.node(), message, flush=True)
    return sys.stdin.isatty() and ui.ask("Type " + token + " to approve, Enter skips") == token


def admin(*args):
    return (["sudo", "-n", "--"] if os.geteuid() else []) + list(args)


def docker(name, *args):
    # Fresh supplementary groups and a fixed local endpoint, independent of shell profiles.
    cmd = ["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "HOME=/nonexistent",
           DOCKER, "--host", HOST, *args]
    if name:
        if not os.geteuid():
            return ["/usr/sbin/runuser", "-u", name, "--", *cmd]
        return ["sudo", "-n", "-H", "-u", name, "--", *cmd]
    return admin(*cmd)


def probe(name):
    code, out = run(*docker(name, "version", "--format", "{{.Server.Version}}"))
    label = name or "Administrator"
    if not code and re.fullmatch(r"[0-9][A-Za-z0-9.+~-]*", out.strip()):
        print(label, "Engine", out.strip(), "DOCKER_OK")
        return "ok"
    if "sudo:" not in out.lower() and "permission denied" in out.lower() and "docker.sock" in out:
        print(label, "Docker socket access denied.")
        return "denied"
    print(label, "Engine check inconclusive. Check sudo authorization, service and client compatibility.")
    return "unknown"


def finish(ui, ok):
    ui.event("verified" if ok else "unverified")
    if ok:
        ui.remember("pending", "")
    else:
        print("Unverified. Review the host before retrying.")
    return ok


def check_user(ui, name, gid):
    result = probe(name)
    if result != "denied" or gid is None or name == "root" or member(name, gid):
        return result == "ok"
    print("Only approve trusted administrators or isolated trusted jobs. Consider rootless Docker.")
    print("No service restart in this step. Confirm a restorable backup and trusted local account.")
    if not approve(ui, "GRANT", "Add " + name + " to docker permanently. Root-equivalent access, "
                   "no package costs. Removing membership requires fresh sessions and cannot undo prior actions."):
        return False
    if socket_group() != gid or account(name) != name or member(name, gid):
        print("Plan changed. Run A again.")
        return False
    ui.remember("pending", "group")
    ui.event("group_pending")
    code, _ = run(*admin("/usr/sbin/usermod", "-aG", "docker", name))
    if not finish(ui, not code and member(name, gid)):
        return False
    print("Membership confirmed. Testing with fresh credentials.")
    return probe(name) == "ok"


def refresh(ui, name, gid):
    owner, pid = unit()
    if not pid or name != owner or gid is None or not member(name, gid):
        return
    active = live_group(pid, gid)
    if active is not False:
        print("Live Jenkins docker group:", active)
        if active is None:
            print("Cannot verify running service groups. Restart skipped.")
        return
    print("Jenkins still has old groups. Check that all builds are idle and a restorable backup exists.")
    if not approve(ui, "IDLE", "Restart jenkins.service for " + name +
                   ". Downtime can interrupt builds and lose work. Confirm idle and backed up."):
        return
    if unit() != (owner, pid) or socket_group() != gid or not member(name, gid):
        print("Service or group changed. Recheck before restarting.")
        return
    ui.remember("pending", "restart")
    ui.event("restart_pending")
    code, _ = run(*admin("/usr/bin/systemctl", "restart", "jenkins.service"), timeout=180)
    user, new = unit()
    if finish(ui, not code and user == name and bool(new) and new != pid and live_group(new, gid) is True):
        print("Jenkins active with refreshed groups.")
        probe(name)


def smoke(ui, name):
    image = "docker.io/library/hello-world:latest"
    if not approve(ui, "RUN", "Run " + image + " as " + name +
                   ". May download and cache an image, use bandwidth and incur registry charges. "
                   "Container auto-removes on exit. Confirm workload and image approval."):
        return
    ui.remember("pending", "smoke")
    ui.event("smoke_pending")
    code, out = run(*docker(name, "run", "--rm", "--network=none", "--cap-drop=ALL",
                            "--security-opt=no-new-privileges", image), timeout=120)
    if code > 0:
        ui.remember("pending", "")
        ui.event("container_failed")
        error = out.lower()
        if "toomanyrequests" in error or "rate limit" in error:
            print("Registry rate limit reached. Retry after quota refresh.")
        elif "no space left" in error:
            print("Docker storage is full. Review disk usage before retrying.")
        elif "permission denied" in error or "unauthorized" in error:
            print("Access denied. Review socket and registry policy for", name)
        elif "certificate" in error or "x509" in error:
            print("Registry certificate verification failed. Review the trusted CA and proxy.")
        else:
            print("Container failed. Check registry connectivity and runtime policy.")
        return
    if finish(ui, not code and "Hello from Docker!" in out):
        print("Container execution verified for", name)
    else:
        print("Check registry access, image policy, network and disk space. Inspect interrupted containers.")


def guide(ui):
    print("Local Linux system Docker only. Fresh account tests do not emulate a Jenkins job environment.")
    login, owner, gid = report()
    if any(Path(p).exists() for p in ("/.dockerenv", "/run/.containerenv")):
        print("Container detected. Choose the actual host for local account repairs.")
        return
    if not login or service() != "active" or not Path(DOCKER).is_file():
        print("Use D to inspect packages, I for missing Docker or S for an inactive service.")
        return
    if os.getenv("DOCKER_CONTEXT") or os.getenv("DOCKER_HOST"):
        print("Custom endpoint configured. Local repairs disabled.")
        return
    code, context = run(DOCKER, "context", "show")
    if code or context.strip() != "default":
        print("Check custom or rootless context first.")
        return
    verify(DOCKER)
    choice = ui.ask("Build account on this host, - skips", field="build_account", default=owner or "jenkins")
    build = account(choice) if choice and choice != "-" else None
    print("Login:", login, "| Selected build account:", build or "skipped")
    if not approve(ui, "CHECK", "Test local Engine as administrator and fresh accounts with sudo. Read only."):
        return
    if os.geteuid() and run("sudo", "-v", write=True)[0]:
        print("Administrator authorization unavailable.")
        return
    if probe(None) != "ok":
        return
    passed = []
    for name in dict.fromkeys([login, build]):
        if name and check_user(ui, name, gid):
            passed.append(name)
            if name == login and gid is not None and member(name, gid) and gid not in os.getgroups():
                print("New login works. Reopen SSH for T. This session retains its original groups.")
            if name == build:
                refresh(ui, name, gid)
        if ui.data.get("pending"):
            return
    if not passed:
        print("No account verified. Use A to retry or P for the recovery plan.")
        return
    if build and build not in passed:
        print("Build account unverified. A login test does not verify Jenkins.")
    if build in passed:
        smoke(ui, build)
    elif login in passed:
        smoke(ui, login)
