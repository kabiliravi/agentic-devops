"""Interactive OpenSSH transport for a trusted Unix physical host."""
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
DEFAULT_PATH = "projects/agentic-devops/skills/onprem/virtualbox-operations"


def path_arg(value):
    if not re.fullmatch(r"[A-Za-z0-9_./][A-Za-z0-9_./-]*", value) or ".." in value.split("/"):
        raise ValueError("Use a simple absolute or home-relative Unix path without spaces or ..")
    return value


def ssh(target, command, interactive=False):
    args = ["ssh", "-tt" if interactive else "-T", *OPTIONS, "--", ssh_target(target), command]
    result = subprocess.run(args, stdout=None if interactive else subprocess.PIPE, text=True,
                            timeout=None if interactive else 90)
    if result.returncode:
        raise ValueError("Remote command incomplete. Check SSH trust, login and remote state before retrying.")
    return result.stdout


def copy(source, dest, tree=False):
    if not shutil.which("scp"):
        raise ValueError("Install the OpenSSH scp client first.")
    args = ["scp", *OPTIONS, *(["-r"] if tree else []), "--", source, dest]
    if subprocess.run(args).returncode:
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


def panel():
    if not shutil.which("ssh"):
        raise ValueError("Install the OpenSSH client using T first.")
    while True:
        nav.location("Remote physical host")
        value = hints.prompt("Trusted host SSH alias or user@host", hints.get("client", "remote"),
                             reader=lambda label: nav.read(label, "main menu"))
        if not value:
            return
        target = ssh_target(value)
        info = ssh(target, 'hostname && id -un && (hostname -I 2>/dev/null || true)')
        lines = info.splitlines()
        if len(lines) < 2:
            raise ValueError("Remote hostname or account unavailable")
        hints.remember("client", remote=target)
        say("Remote physical host", ascii(lines[0]), "| SSH login", ascii(lines[1]))
        if len(lines) > 2:
            say("Remote IP addresses", ascii(lines[2].strip()))
        while True:
            nav.location("Remote physical host", target)
            say("1 Inspect host and registered VMs", icon="🔍")
            say("2 Run the remote VirtualBox launcher", icon="🖥️")
            say("3 Copy launcher runtime to a new remote directory", icon="📦")
            say("4 Send a local file", icon="📤")
            say("5 Fetch a remote file", icon="📥")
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
            elif key in ("2", "3", "4", "5"):
                {"2": launch, "3": stage, "4": upload, "5": download}[key](target)
