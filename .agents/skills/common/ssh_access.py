# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""SSH key enrollment for Linux accounts. Run on the initiating workstation."""
import base64
import hashlib
import os
from pathlib import Path
import re
import shlex
import subprocess

USER = r"[A-Za-z_][A-Za-z0-9_.-]{0,62}[$]?"
TARGET = USER + r"@[A-Za-z0-9][A-Za-z0-9.-]{0,252}"


class AccessError(ValueError):
    pass


def validate(target,port):
    if not re.fullmatch(TARGET,target) or not re.fullmatch("[0-9]{1,5}",str(port)) or not 1 <= int(port) <= 65535:
        raise AccessError("Expected account@hostname or account@IPv4 and port 1-65535.")


def generate(path, confirm):
    if any((base/".git").exists() for base in path.parents):
        raise AccessError("Cannot generate a key inside Git.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(os.path.lexists(str(path)+ext) for ext in ("", ".pub")):
        raise AccessError("Key already exists. Choose reuse or rotate instead.")
    print("Persistent key without a passphrase for unattended SSH.", path)
    confirm("GENERATE", path.name)
    if subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-C","ssh-access","-f",str(path)],
                      stdin=subprocess.DEVNULL, timeout=30).returncode:
        raise AccessError("Key generation failed.")


def identity(path):
    if not path.is_absolute() or path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise AccessError("Select a regular private key file by absolute path.")
    if any((base/".git").exists() for base in path.parents):
        raise AccessError("Select a private key outside Git working trees.")
    if os.name != "nt" and (path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077):
        raise AccessError("SSH key must be private to this OS account.")
    data = path.read_bytes()
    result = subprocess.run(["ssh-keygen","-y","-P","","-f",str(path)], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=15)
    fields = result.stdout.split()
    if result.returncode or len(fields)<2 or fields[0] not in (b"ssh-ed25519",b"ssh-rsa") or data != path.read_bytes():
        raise AccessError("Expected an unchanged, unencrypted deployment SSH key.")
    blob = base64.b64decode(fields[1], validate=True)
    fingerprint = base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")
    return data, b" ".join(fields[:2]).decode("ascii"), "SHA256:" + fingerprint


def connect(target, command, path=None, *, port="22", login_key=None, run_external=subprocess.run):
    validate(target,port)
    opts = ["ssh","-F","none","-p",str(port),"-o","ConnectTimeout=12","-o","ForwardAgent=no"]
    if path:
        opts += ["-T","-o","StrictHostKeyChecking=yes","-o","BatchMode=yes","-o","IdentitiesOnly=yes",
                 "-o","IdentityAgent=none","-o","PreferredAuthentications=publickey","-i",str(path)]
    else:
        print("Verify first-use host fingerprint against the server console before accepting.")
        if login_key:
            opts += ["-o","IdentitiesOnly=yes","-i",str(login_key)]
        opts += ["-t","-o","StrictHostKeyChecking=ask"]
    from skill_vault import login_run
    if login_run(run_external,opts+[target,command],target,port,
                 enabled=not (path or login_key),timeout=120).returncode:
        raise AccessError("SSH failed. Verify host trust, account, port and key permissions.")


def operator_login(host,user,ask,menu,port):
    default = "Enter = "+user if user else "Enter cancels"
    operator = ask(f"Existing SSH username on {host} [{default}] > ") or user
    if not re.fullmatch(USER,operator):
        raise AccessError("Invalid operator account.")
    title = f"Current login from this computer to {operator}@{host} on port {port}"
    choices = {"D":"Normal SSH login | password if prompted, agent or default key",
               "K":"Select an existing login key file on this computer",
               "0":"Cancel SSH login"}
    print("Enter passwords only at the SSH password prompt after approval.")
    print("The operator login key stays on this computer.")
    if menu:
        method = menu(title,choices)
    else:
        print(title)
        method = ask("[Enter] Normal login  [K] Local login key  [X] Cancel > ").upper() or "D"
    if method not in ("D","K"):
        raise AccessError("Public key installation cancelled.")
    login_key = None
    if method=="K":
        value = ask(f"Private key already used for {operator}@{host} on THIS computer (Enter cancels) > ").strip('"')
        if not value:
            raise AccessError("Public key installation cancelled.")
        login_key = Path(value).expanduser()
        if not login_key.is_absolute() or login_key.suffix.lower()==".pub" or not login_key.is_file():
            raise AccessError("Choose an existing local private key by absolute path, or use normal SSH login.")
    return operator,login_key


def authorize(target, public, fingerprint, *, ask, confirm, port="22", run_external=subprocess.run, menu=None, operator_default=None):
    validate(target,port)
    user, host = target.split("@")
    print("Install the public key for",target,"on port",port)
    print("Use an account that can already log in to this destination. Another account needs sudo as",user)
    operator,login_key = operator_login(host,operator_default or user,ask,menu,port)
    print("Grant persistent shell access to", target, fingerprint, "using", operator)
    print("Appends a public key to authorized_keys and restricts permissions to its owner.")
    confirm("AUTHORIZE", target+":"+str(port))
    script = r'''set -eu
umask 077
cd "$HOME"
test ! -L .ssh
mkdir -p .ssh
chmod 700 .ssh
cd .ssh
test ! -L authorized_keys
[ -e authorized_keys ] || touch authorized_keys
test -f authorized_keys
chmod 600 authorized_keys
if grep -Fq "$1" authorized_keys; then echo "Key already present"
else
  test "$?" = 1
  printf '\n%s ssh-access\n' "$1" >> authorized_keys
fi'''
    prefix = "" if user == operator else "sudo -H -u " + user + " -- "
    connect(operator+"@"+host,prefix+"sh -c "+shlex.quote(script)+" sh "+shlex.quote(public),
            port=port,login_key=login_key,run_external=run_external)


def test_command(target):
    return 'test "$(id -un)" = '+shlex.quote(target.split("@")[0])+" && printf 'Signed in as: ' && id -un && printf 'Destination machine: ' && hostname"


def linux(console):
    ui = console.UI("linux-server-admin")
    def ask(label):
        return ui.ask(label.rstrip(" >"))
    def confirm(verb, value):
        phrase = verb+" "+value
        if ui.ask("Type "+phrase+" to continue") != phrase:
            raise AccessError("Cancelled.")
    try:
        action = ui.ask("Existing SSH key | A authorize, T test only, Enter back").upper()
        if action not in ("A","T"):
            return
        host = ui.ask("Destination hostname or IPv4")
        account = ui.ask("Destination SSH account")
        port = ui.ask("SSH port", default="22")
        target = account+"@"+host
        validate(target,port)
        port = str(int(port))
        value = ui.ask("Existing private key path (Enter back)").strip('"')
        if not value:
            return
        path = Path(value).expanduser()
        _,public,fp = identity(path)
        print("Selected",path,fp)
        if action=="A":
            authorize(target,public,fp,ask=ask,confirm=confirm,port=port)
        confirm("TEST",target+":"+port)
        connect(target,test_command(target),path,port=port)
        print("SSH verified.",target)
    except AccessError as exc:
        print("Stopped |",exc)
    except (ValueError,OSError,subprocess.SubprocessError):
        print("Check OpenSSH tools, account, permissions and network. Reuse the same key on retry.")
    except console.Jump:
        return
