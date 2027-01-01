# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""SSH to the controller. Only a validated public key returns to the CLI."""
import base64
import importlib.util
import json
from pathlib import Path
import re
import socket
import shlex
import shutil
import subprocess
import sys
import zlib

from controller import Problem
from runtime import UI, Jump
import terminal


def provider():
    script = Path(__file__).resolve().parents[2]/"bitbucket/scripts/bitbucket_cloud.py"
    if not script.is_file() or script.resolve() != script:
        raise Problem("Install the bitbucket skill alongside jenkins in the same trusted checkout.")
    spec = importlib.util.spec_from_file_location("bitbucket_cloud", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def connection(host, port, login, first=False):
    if not re.fullmatch(r"[a-zA-Z0-9_:][a-zA-Z0-9_.:-]{0,252}", host) or not re.fullmatch(
            r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,100}", login):
        raise Problem("Use a simple SSH hostname, alias and account.")
    if not re.fullmatch("[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
        raise Problem("Invalid SSH port.")
    return ["ssh", "-o", "StrictHostKeyChecking=" + ("ask" if first else "yes"),
            "-o", "ClearAllForwardings=yes", "-o", "ForwardAgent=no", "-o", "ConnectTimeout=12",
            "-o", "NumberOfPasswordPrompts=1", "-p", port, "-l", login]


class UnresolvedHost(Exception):
    pass


def run_login(args, **kwargs):
    from skill_vault import login_run
    user = args[args.index("-l")+1]
    return login_run(terminal.run_external,args,user+"@"+args[-2],args[args.index("-p")+1],**kwargs)


def identify(host, port, login):
    command = ("test -x /usr/bin/python3 && test -x /usr/bin/ssh-keygen && "
               "id jenkins >/dev/null && systemctl is-active --quiet jenkins.service && "
               "hostname && id -un")
    result = run_login(connection(host, port, login, True) + ["-T", host, command],
                            stdout=subprocess.PIPE, timeout=90)
    if result.returncode == 255:
        # Give OpenSSH aliases and proxy configurations the first attempt.
        try:
            socket.getaddrinfo(host, int(port))
        except socket.gaierror:
            raise UnresolvedHost from None
    lines = result.stdout.decode("ascii", "replace").strip().splitlines()
    if result.returncode or len(lines) != 2 or lines[1] != login or not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,252}", lines[0]):
        return ""
    return lines[0]


# A password reset never enables password authentication globally. Check the
# effective account policy first. The user's existing admin session stays open.
ENABLE = r'''set -eu
test "$(hostname)" = "$1"
entry=$(getent passwd jenkins)
shell=$(printf '%s\n' "$entry" | cut -d: -f7)
case "$shell" in
  /bin/bash|/bin/sh|/usr/bin/bash|/usr/bin/sh) change=no ;;
  /usr/sbin/nologin|/sbin/nologin|/bin/false|/usr/bin/false) change=yes ;;
  *) echo 'Unknown service shell. Ask the host administrator.'; exit 1 ;;
esac
set -- $SSH_CONNECTION
policy=$(sudo /usr/sbin/sshd -T -C "user=jenkins,addr=$1,host=$1,laddr=$3,lport=$4")
if ! printf '%s\n' "$policy" | grep -qx 'passwordauthentication yes'; then
  echo 'Server password login is disabled. Use the sudo workflow. No SSH policy changed.'
  exit 1
fi
echo "Current shell: $shell. Record it for rollback. Save the new password in your password manager."
echo 'Resetting the password cannot restore the previous password. Confirm recovery access.'
printf 'Type RESET to set a new jenkins password and allow an interactive shell: '
read -r ok
test "$ok" = RESET
sudo passwd jenkins
if test "$change" = yes; then sudo /usr/sbin/usermod -s /bin/bash jenkins; fi
echo 'Remember the new password. A fresh SSH login will be checked.'
'''


def select_login(ui, host, port):
    print("Verify any first-use SSH fingerprint against the VM console. Stop on a mismatch.")
    print("Connecting as jenkins on", host)
    login = "jenkins"
    name = identify(host, port, login)
    if not name:
        print("Direct login unavailable or checks failed. Verify Linux, Jenkins service, Python 3 and OpenSSH.")
        login = ui.ask("SSH administrator with sudo (blank cancels)", default=ui.data.get("admin:" + host, ""))
        if not login or login == "-":
            return
        name = identify(host, port, login)
        if not name:
            raise Problem("SSH or host checks failed. No changes made.")
        ui.remember("admin:" + host, login)
    print("SSH target", name, "|", login + "@" + host, "| port", port)
    if login == "jenkins":
        print("SSH login as jenkins succeeded. No password reset is needed.")
    print("Check the hostname against your VM console or inventory before continuing.")
    while True:
        answer = ui.ask(f"Type {name} to confirm the Jenkins host, or ! to cancel").strip()
        if answer == name:
            break
        if answer == "!":
            print("Host confirmation cancelled. No account or key changes made.")
            return
        if not answer:
            print("Hostname required. Enter alone does not confirm the host.")
        else:
            print("Hostname mismatch. Stop with ! if this is the wrong VM. No changes made.")
    if login != "jenkins":
        print("Enter uses sudo as jenkins without changing the account. E enables direct login if permitted.")
        print("Direct login exposes controller data and job privileges. Confirm backup and recovery access first.")
        choice = ui.ask("Enter for sudo, E for password setup, X cancels").upper()
        if choice == "E":
            result = run_login(connection(host, port, login) +
                                    ["-tt", host, "sh -c " + shlex.quote(ENABLE) + " setup " + shlex.quote(name)])
            if result.returncode or identify(host, port, "jenkins") != name:
                raise Problem("Direct SSH not verified. Inspect account state. Retry using sudo without another reset.")
            login = "jenkins"
        elif choice:
            return
    return name, login


def remote_command(args, admin):
    source = Path(__file__).with_name("jenkins_host.py")
    if source.is_symlink():
        raise Problem("Linked helper refused.")
    vault = source.with_name("skill_vault.py")
    if vault.is_symlink():
        raise Problem("Linked credential helper refused.")
    data = vault.read_bytes() + b"\n" + source.read_bytes() + b"\nmain(" + json.dumps(args).encode("ascii") + b")\n"
    encoded = base64.b64encode(zlib.compress(data)).decode("ascii")
    code = "import base64,zlib;exec(zlib.decompress(base64.b64decode('" + encoded + "')))"
    return ("sudo -H -u jenkins -- " if admin else "") + "/usr/bin/python3 -I -B -c " + shlex.quote(code)


@terminal.external_console()
def receive(command):
    # Stream the remote terminal, including sudo/getpass prompts. No transcript or secret logging.
    public = None
    buf = bytearray()
    from skill_vault import password_command,ssh_options
    with subprocess.Popen(password_command(command), stdout=subprocess.PIPE, bufsize=0, **ssh_options()) as child:
        try:
            while True:
                chunk = child.stdout.read(4096)
                if not chunk:
                    break
                sys.stdout.write(chunk.decode("utf8", "replace"))
                sys.stdout.flush()
                buf.extend(chunk)
                while b"\n" in buf:
                    line, _, rest = buf.partition(b"\n")
                    buf = bytearray(rest)
                    if line.startswith(b"BITBUCKET_PUBLIC "):
                        public = line.decode("ascii").strip().split(" ", 1)[1]
                if len(buf) > 4096:
                    buf.clear()
            if child.wait() or not public:
                raise Problem("No verified public key returned. Inspect Jenkins before retrying.")
            return public
        except BaseException:
            if child.poll() is None:
                child.terminate()
            raise


def verify_repo(ui, host, port, login, name, repo, label, site="bitbucket.org"):
    if site not in ("bitbucket.org", "ssh.bitbucket.org"):
        raise Problem("Invalid Bitbucket SSH host.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or not re.fullmatch(
            r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", label):
        raise Problem("Invalid repository or SSH credential label.")
    print("Check read access as jenkins on the controller using only the managed key for", site)
    print("This does not test a separate build agent or an existing Pipeline job.")
    if ui.ask("V to test repository read access, Enter skips").upper() != "V":
        return False
    # The shell runs as jenkins. Resolve the path there, never on the operator machine.
    identity = "~/.ssh/bitbucket-" + label + "/id_ed25519"
    ssh = ("ssh -F /dev/null -o BatchMode=yes -o IdentitiesOnly=yes -o IdentityAgent=none "
           "-o StrictHostKeyChecking=yes -o ConnectTimeout=15 -i " + identity)
    script = ("set -eu; test \"$(hostname)\" = " + shlex.quote(name) +
              "; test \"$(id -un)\" = jenkins; cd /; "
              "unset GIT_SSH_COMMAND GIT_SSH; GIT_TERMINAL_PROMPT=0 git -c core.sshCommand=" + shlex.quote(ssh) +
              " ls-remote git@" + site + ":" + repo + ".git HEAD >/dev/null")
    command = ("sudo -H -u jenkins -- " if login != "jenkins" else "") + "sh -c " + shlex.quote(script)
    result = run_login(connection(host, port, login) + ["-tt", host, command])
    if result.returncode:
        print("Repository read unverified. Check the bitbucket.org host key separately from "
              "ssh.bitbucket.org, the access key fingerprint, repository and Git installation.")
        return False
    print("Verified repository read access with the managed key for", repo)
    return True


def setup(c, api, ui, repo="", folder=None, credential_id=None):
    from workflow import job_path
    if not sys.stdin.isatty() or not sys.stdout.isatty() or not shutil.which("ssh"):
        raise Problem("Open an interactive terminal with the OpenSSH client installed.")
    hint = c.parts.hostname if c else ""
    host = ui.ask("Jenkins Linux SSH IP address, hostname or alias", default=ui.data.get("ssh_host:" + hint) or hint or ui.data.get("ssh_host", ""))
    if not host:
        return
    port = ui.ask("SSH port", default=ui.data.get("port:" + host, "22"))
    from git_access import retry_address
    while True:
        connection(host, port, "jenkins")
        try:
            selected = select_login(ui, host, port)
            break
        except UnresolvedHost:
            host = retry_address(host, hint, ui.ask)
            if not host:
                return
    if not selected:
        return
    ui.remember("ssh_host:" + hint, host)
    ui.remember("port:" + host, port)
    name, login = selected
    source = repo or ui.ask("Bitbucket workspace/repository or SSH clone URL", default=ui.data.get("repository", ""))
    repo = api.repository(source)
    site = "ssh.bitbucket.org" if source.startswith(("git@ssh.bitbucket.org:", "ssh://git@ssh.bitbucket.org/")) else "bitbucket.org"
    url = "ssh://git@" + site + "/" + repo + ".git"
    ui.remember("repository", url if site == "ssh.bitbucket.org" else repo)
    label = credential_id or api.label_for(ui)
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", label):
        raise Problem("Unsupported deploy key credential ID.")
    print("Bitbucket repository", repo, "| Jenkins credential ID", label)
    if folder is None:
        scope = ui.ask("Jenkins folder (blank for controller-wide credentials)")
        folder = job_path(scope) if scope else ""
    context = c.parts.path.rstrip("/") if c else ui.ask("Jenkins context path (blank for root)").rstrip("/")
    if not re.fullmatch(r"(?:/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*)*", context):
        raise Problem("Invalid Jenkins context path.")
    domain = context + "/" + folder + "credentials/store/" + ("folder" if folder else "system") + "/domain/_/"
    local_port = ui.ask("Jenkins HTTP port on the VM loopback interface", default=ui.data.get("http:" + host, "8080"))
    if not re.fullmatch(r"[0-9]{1,5}", local_port) or not 1 <= int(local_port) <= 65535:
        raise Problem("Invalid Jenkins port.")
    ui.remember("http:" + host, local_port)
    print("Only enter your Jenkins web login at the verified remote prompt. The Linux and API passwords differ.")
    command = remote_command([repo, label, domain, int(local_port), name, context], login != "jenkins")
    ui.remember("pending", "jenkins")
    from skill_vault import ssh_login, ssh_verified
    with ssh_login(host,port,login):
        public = receive(connection(host, port, login) + ["-tt", host, command])
        ssh_verified()
    mark = api.fingerprint(public)
    print("Public key fingerprint", mark)
    print("Repository settings > Access keys > Add key | Label", label)
    print(public)
    print("A uploads via Bitbucket API. Enter lets you paste the public key above manually.")
    ui.remember("pending", "")
    if ui.ask("A to register automatically").upper() != "A":
        print("Manual registration selected. Verify the matching fingerprint in Bitbucket before using SSH.")
        print("SSH URL:", url, "| credentialsId:", label)
        verify_repo(ui, host, port, login, name, repo, label, site)
        return
    try:
        if not api.publish(ui, api.login(ui, repo), label, public):
            return
    except api.UploadRejected as exc:
        print(exc)
        print("Registration unconfirmed. The key may have access through another identity.")
        if verify_repo(ui, host, port, login, name, repo, label, site):
            print("SSH works. Review key ownership and permissions before using it in Jenkins.")
        return
    if not verify_repo(ui, host, port, login, name, repo, label, site):
        print("Bitbucket key registered. Jenkins repository access remains unverified.")
        return
    print("Use", url, "| credentialsId", label, "| Verify agent host keys. Existing jobs are unchanged.")
    return url, label


def link(c=None, repo="", folder=None, ui=None, credential_id=None):
    api = provider()
    ui = ui or UI("bitbucket")
    try:
        return setup(c, api, ui, repo, folder, credential_id)
    except api.KeyProblem as exc:
        raise Problem(str(exc)) from None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise Problem("SSH incomplete. Inspect the host and credential stores before retrying.") from None
    except Jump:
        print("Cancelled. Verify any pending registration.")
    finally:
        terminal.refresh()
