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


def location(target, key):
    suffix = hashlib.sha256((target + "/" + key).encode()).hexdigest()[:20]
    folder = Path.home().resolve()/".ssh"
    if folder.is_symlink() or folder.resolve() != folder:
        raise AccessError("Check the SSH directory.")
    return folder/("jenkins-deploy-" + suffix)


def generate(path, confirm):
    if any((base/".git").exists() for base in path.parents):
        raise AccessError("Cannot generate a key inside Git.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(os.path.lexists(str(path)+ext) for ext in ("", ".pub")):
        raise AccessError("Key already exists. Choose reuse or rotate instead.")
    print("Persistent key without a passphrase for unattended SSH.", path)
    confirm("GENERATE", path.name)
    if subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-C","jenkins-deploy","-f",str(path)],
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
    if run_external(opts+[target,command], timeout=120).returncode:
        raise AccessError("SSH failed. Verify host trust, account, port and key permissions.")


def authorize(target, public, fingerprint, *, ask, confirm, port="22", run_external=subprocess.run):
    validate(target,port)
    user, host = target.split("@")
    operator = ask("SSH login (Enter uses destination account, other user requires sudo) > ") or user
    if not re.fullmatch(USER,operator):
        raise AccessError("Invalid operator account.")
    login_key = ask("Existing SSH login key path (Enter uses normal login) > ").strip('"')
    if login_key and not Path(login_key).is_file():
        raise AccessError("Login key unavailable.")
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
  printf '\n%s jenkins-deploy\n' "$1" >> authorized_keys
fi'''
    prefix = "" if user == operator else "sudo -H -u " + user + " -- "
    connect(operator+"@"+host,prefix+"sh -c "+shlex.quote(script)+" sh "+shlex.quote(public),
            port=port,login_key=login_key,run_external=run_external)


def test_command(target):
    return 'test "$(id -un)" = '+shlex.quote(target.split("@")[0])+" && id -un && hostname"


def linux(console):
    ui = console.UI("linux-server-admin")
    def ask(label):
        return ui.ask(label.rstrip(" >"))
    def confirm(verb, value):
        phrase = verb+" "+value
        if ui.ask("Type "+phrase+" to continue") != phrase:
            raise AccessError("Cancelled.")
    try:
        host = ui.ask("Destination hostname or IPv4")
        account = ui.ask("Destination SSH account")
        port = ui.ask("SSH port", default="22")
        target = account+"@"+host
        validate(target,port)
        port = str(int(port))
        key = ui.ask("Deployment credential ID or local key label")
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}",key):
            raise AccessError("Invalid label.")
        path = location(target if port=="22" else target+":"+port,key)
        print("Target",target,"port",port,"| Local key",path)
        choice = ui.ask("G generate new key, I use existing key, Enter back").upper()
        if choice=="G":
            generate(path,confirm)
        elif choice=="I":
            path = Path(ui.ask("Private key path",default=str(path)).strip('"')).expanduser()
        else:
            return
        _,public,fp = identity(path)
        print("Selected",path,fp)
        if choice=="G" or ui.ask("Install public key on destination? [y/N]").lower()=="y":
            authorize(target,public,fp,ask=ask,confirm=confirm,port=port)
        confirm("TEST",target+":"+port)
        connect(target,test_command(target),path,port=port)
        print("SSH verified. In Jenkins select I and reuse this key path:",path)
    except AccessError as exc:
        print("Stopped |",exc)
    except (ValueError,OSError,subprocess.SubprocessError):
        print("Check OpenSSH tools, account, permissions and network. Reuse the same key on retry.")
    except console.Jump:
        return
