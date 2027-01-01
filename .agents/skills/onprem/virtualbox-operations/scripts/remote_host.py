"""Interactive OpenSSH transport for a trusted Linux guest or Unix physical host."""
from datetime import datetime
import hashlib
import json
import shlex
from pathlib import Path, PurePosixPath
import os
import re
import shutil
import subprocess
import tempfile

from application_health import ssh_target
from console_ui import ask, say
import navigation as nav
import prompt_defaults as hints

ROOT = Path(__file__).resolve().parent.parent
OPTIONS = ["-oStrictHostKeyChecking=yes", "-oForwardAgent=no", "-oClearAllForwardings=yes",
           "-oConnectTimeout=10", "-oNumberOfPasswordPrompts=1"]
DEFAULT_PATH = "projects/agentic-devops/.agents/skills/onprem/virtualbox-operations"


def path_arg(value):
    if not re.fullmatch(r"[A-Za-z0-9_./][A-Za-z0-9_./-]*", value) or ".." in value.split("/"):
        raise ValueError("Use a simple absolute or home-relative Unix path without spaces or ..")
    return value


def ssh(target, command, interactive=False, payload=None):
    args = ["ssh", "-tt" if interactive else "-T", *OPTIONS, "--", ssh_target(target), command]
    from skill_vault import login_run
    result = login_run(subprocess.run,args,target,input=payload, stdout=None if interactive else subprocess.PIPE, text=True,
                            timeout=None if interactive else 90)
    if result.returncode and " --json" in command:
        raise ValueError("Remote health failed. Check hostname, login, Linux Python 3 and SSH trust. "
                         "For a stale or modified copy, upload again with option 2.")
    if result.returncode:
        raise ValueError("Remote command incomplete. Check SSH trust, login and remote state before retrying.")
    return result.stdout


def copy(source, dest, tree=False):
    if not shutil.which("scp"):
        raise ValueError("Install the OpenSSH scp client first.")
    args = ["scp", *OPTIONS, *(["-r"] if tree else []), "--", source, dest]
    from skill_vault import login_run
    remote = next((v.split(":",1)[0] for v in (source,dest) if re.match(r"^[\w.-]+@[\w.-]+:",v)),"")
    if login_run(subprocess.run,args,remote).returncode:
        raise ValueError("SCP incomplete. Review any partial files before retrying.")


def approve(token, target, detail):
    say("Remote SSH destination", target, "|", detail)
    return ask(f"Type {token} {target} to continue, Enter cancels: ") == f"{token} {target}"


def new_folder(target):
    value = ssh(target, "cd \"$HOME\" && umask 077 && mktemp -d vbox-transfer.XXXXXXXXXX").strip()
    if not re.fullmatch(r"vbox-transfer\.[a-zA-Z0-9]{10}", value):
        raise ValueError("Could not verify the new private remote directory")
    say("New directory in remote home", value)
    return value


def stage(target):
    if not approve("UPLOAD", target, "Copy launcher scripts and templates into a new private directory"):
        return
    with tempfile.TemporaryDirectory() as tmp:
        bundle = Path(tmp) / "virtualbox-operations"
        files = [ROOT/"start.sh", *(ROOT/"scripts").glob("*.py"), *(ROOT/"scripts").glob("*.sh"),
                 *(ROOT/"assets"/"templates").rglob("*.in")]
        for source in files:
            if not source.is_file() or source.resolve() != source:
                raise ValueError("Unexpected linked or missing source file")
            output = bundle / source.relative_to(ROOT)
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, output)
        folder = new_folder(target)
        copy(str(bundle), f"{target}:{folder}/", tree=True)
        path = folder + "/" + bundle.name
        hints.remember(target, path=path)
        say("Runtime copied. Select 2 to run", path, "on", target)


def launch(target):
    location = path_arg(hints.prompt("Remote skill directory relative to home or absolute",
                                     hints.get(target, "path") or DEFAULT_PATH))
    if not approve("RUN", target, "Run the remote host menu in " + location):
        return
    say("Remote session. Exit the remote launcher with 0 to return here.")
    command = f'cd "$HOME" && cd {location} && test -f ./start.sh && exec /bin/sh ./start.sh host'
    ssh(target, command, interactive=True)
    hints.remember(target, path=location)


def upload(target):
    source = Path(ask("Local regular file to send: ").strip()).expanduser().absolute()
    if source.is_symlink() or not source.is_file():
        raise ValueError("Choose one regular file")
    name = path_arg(source.name)
    if approve("SEND", target, f"{source} to new directory in remote home"):
        folder = new_folder(target)
        copy(str(source), f"{target}:{folder}/{name}")
        say("Uploaded", folder + "/" + name)


def download(target):
    source = path_arg(ask("Remote file (absolute or relative to home): ").strip())
    name = PurePosixPath(source).name
    if not name or (os.name == "nt" and Path(name).is_reserved()):
        raise ValueError("Choose a remote file")
    parent = Path(hints.prompt("Local destination directory", str(Path.home()))).expanduser().resolve(strict=True)
    if not parent.is_dir():
        raise ValueError("Local directory required")
    if approve("FETCH", target, f"{source} into a fresh directory under {parent}"):
        folder = Path(tempfile.mkdtemp(prefix="vbox-download-", dir=parent))
        destination = folder / name
        say("Local directory", folder)
        copy(f"{target}:{source}", str(destination))
        if not destination.is_file() or destination.is_symlink():
            raise ValueError("Downloaded file could not be verified")
        say("Downloaded", destination)


PROBE = ROOT / "scripts" / "health_probe.py"


def health_copy(target, role):
    if PROBE.is_symlink() or not PROBE.is_file():
        raise ValueError("Missing or linked local health probe")
    if not approve("UPLOAD", target, "Copy only the read-only Linux health script to the SSH user's home"):
        return None
    if not shutil.which("scp"):
        raise ValueError("Install the OpenSSH scp client first.")
    folder = new_folder(target)
    path = folder + "/health_probe.py"
    copy(str(PROBE), f"{target}:{path}")
    hints.remember((role, target), health_path=path)
    say("Remote file", "~/" + path)
    say("To run later on that machine", f"python3 -I -B ~/{path} {role}")
    return path


def health_run(target, role, machine, login, path=None):
    from vm_health import dashboard, validated_rows, health_probe

    if role not in ("guest", "host"):
        raise ValueError("Unknown health role")
    if PROBE.is_symlink() or not PROBE.is_file():
        raise ValueError("Missing or linked local health probe")
    source = PROBE.read_bytes()
    if path is not None:
        if not re.fullmatch(r"vbox-transfer\.[A-Za-z0-9]{10}/health_probe\.py", path):
            raise ValueError("Enter the home-relative path printed by Copy health script")
        digest = hashlib.sha256(source).hexdigest()
        command = (f'cd "$HOME" && printf "%s  %s\\n" {digest} {path} | sha256sum --check --status - '
                   f'&& exec python3 -I -B {path} {role} --json')
        detail = f"Verify SHA-256 and run ~/{path}"
    else:
        command = f"exec python3 -I -B - {role} --json"
        detail = "Run directly over SSH without copying a file"
    if not approve("RUN", target, f"{detail} on {role} {ascii(machine)} as {ascii(login)}"):
        return
    say("Sampling remote Linux counters for five seconds. SSH may prompt for login.")
    # Verify the same SSH account and host on the connection that actually runs the check.
    guard = (f'test "$(hostname)" = {shlex.quote(machine)} && '
             f'test "$(id -un)" = {shlex.quote(login)} && ')
    raw = ssh(target, guard + command, payload=None if path else source.decode("utf-8"))
    try:
        item = json.loads(raw)
        if (item["role"], item["name"], item["login"]) != (role, machine, login):
            raise ValueError("Different endpoint")
        rows, notes = validated_rows(item, (*health_probe.READERS, "Latency"))
        if role == "host":
            if "VirtualBox" in item["errors"]:
                notes.append("VirtualBox inventory unavailable for this login.")
            else:
                counts = [item[k] for k in ("registered", "running")]
                if not all(type(n) is int and n >= 0 for n in counts):
                    raise ValueError
                notes.append(f"VirtualBox for this account | {counts[0]} registered, {counts[1]} running.")
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Unexpected health response or changed target. No dashboard saved.") from exc
    notes.append("Latency measures TCP to 127.0.0.1:22 on the target. It excludes the workstation network path.")
    directory = Path(tempfile.mkdtemp(prefix="vbox-health-", dir=Path.home()))
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    dashboard(directory / f"{role}.health.html", "Remote health | " + ascii(machine),
              f"{stamp} | SSH account {ascii(login)} | {role}", rows, notes, subject=role.title())


def health_menu(target, role, machine, login):
    while True:
        nav.location("Remote " + role, target, "Linux health")
        say("1 Run health directly over SSH", icon="📊")
        say("2 Copy health script to remote home and offer to run", icon="📦")
        say("3 Verify and run a previously copied health script", icon="🔄")
        say("0 Return", icon="🔙")
        try:
            key = nav.read("Health action: ", "host actions" if role == "host" else "guest selection")
        except nav.Jump as jump:
            if jump.code == nav.PARENT:
                return
            raise
        if key in ("", "0"):
            return
        if key not in ("1", "2", "3"):
            continue
        path = None
        if key == "2":
            path = health_copy(target, role)
            if not path:
                continue
        if key == "3":
            path = hints.prompt("Health script path relative to remote home",
                                hints.get((role, target), "health_path"))
            if not path:
                continue
        health_run(target, role, machine, login, path)


def panel(role="host"):
    field = "client" if role == "guest" else "remote"
    label = "Remote guest VM" if role == "guest" else "Remote physical host"
    if not shutil.which("ssh"):
        raise ValueError("Install the OpenSSH client using T first.")
    while True:
        nav.location(label)
        value = hints.prompt(f"Trusted {role} SSH alias or user@host", hints.get("client", field),
                             reader=lambda label: nav.read(label, "main menu"))
        if not value:
            return
        target = ssh_target(value)
        hints.remember("client", **{field: target})
        info = ssh(target, 'hostname && id -un && (hostname -I 2>/dev/null || true)')
        lines = info.splitlines()
        if len(lines) < 2:
            raise ValueError("Remote hostname or account unavailable")
        say(label, ascii(lines[0]), "| SSH login", ascii(lines[1]))
        if len(lines) > 2:
            say("Remote IP addresses", ascii(lines[2].strip()))
        if role == "guest":
            health_menu(target, role, lines[0], lines[1])
            continue
        while True:
            nav.location(label, target)
            say("1 Inspect host and registered VMs", icon="🔍")
            say("2 Run the remote VirtualBox launcher", icon="🖥️")
            say("3 Copy launcher runtime to a new remote directory", icon="📦")
            say("4 Send a local file", icon="📤")
            say("5 Fetch a remote file", icon="📥")
            say("6 Run or copy physical host health checks", icon="📊")
            say("0 Return to main menu", icon="🔙")
            try:
                key = nav.read("Remote action: ", "host selection")
            except nav.Jump as jump:
                if jump.code == nav.PARENT:
                    break
                return
            if key in ("", "0"):
                return
            if key == "1":
                ssh(target, "hostname && id -un && VBoxManage list vms && VBoxManage list runningvms", True)
            elif key == "6":
                health_menu(target, role, lines[0], lines[1])
            elif key in ("2", "3", "4", "5"):
                {"2": launch, "3": stage, "4": upload, "5": download}[key](target)
