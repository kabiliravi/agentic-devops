# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Keep workstation SSH, Jenkins authentication and repository checkout separate."""
import re
import ipaddress
import sys
from terminal import ask as input
import shlex
import terminal
from pathlib import Path
from urllib.parse import urlsplit

from controller import Problem, normalize
from session import session, safe


def ssh_url(value):
    # Accept common Git SCP syntax and ssh:// URLs, always with the Git service user.
    match = re.fullmatch(r"git@([A-Za-z0-9_.-]+):(.+)", value)
    if match:
        value = "ssh://git@" + match[1] + "/" + match[2]
    if not re.fullmatch(r"ssh://git@[A-Za-z0-9.-]+(?::[0-9]+)?/[A-Za-z0-9_./~-]+", value):
        raise Problem("Use git@host:owner/repo.git or ssh://git@host:port/owner/repo.git.")
    u = urlsplit(value)
    normalize("https://" + u.netloc[4:])
    if u.hostname.startswith("-") or any(p in ("", ".", "..") for p in u.path[1:].split("/")):
        raise Problem("Check the SSH host and repository path.")
    return value


def choose_ssh(repo):
    default = ""
    u = urlsplit(repo)
    if u.scheme == "ssh":
        default = repo
    elif u.hostname in ("github.com", "gitlab.com", "bitbucket.org") and u.port is None:
        default = f"ssh://git@{u.hostname}{u.path.removesuffix('.git')}.git"
    print("Compare with the repository Clone > SSH address before choosing a credential.")
    value = ssh_url(session.ask("ssh_repo", "SSH clone URL", default))
    session.remember("ssh_repo", value)
    return value


def manual():
    print("""
Git credentials on Windows or Unix | no SSH login to Jenkins required
1. Open Jenkins over trusted HTTPS or a verified tunnel. Select your job folder
   > Credentials > folder store > Global credentials > Add Credentials.
   Root alternative: Manage Jenkins > Credentials > System > Global credentials.
   Root credentials can be used across the controller. Prefer a restricted folder.
2. For HTTPS choose Username with password. Use the Git provider username
   and a repository-read token in Password. Bitbucket Cloud Git usernames:
   Repository, project or workspace settings > Access tokens: x-token-auth
   Atlassian account > Security > API tokens: x-bitbucket-api-token-auth
   Never enter your Jenkins login token here.
3. For SSH first obtain a dedicated repository key pair. If needed, in a
   private workstation terminal run the following with a fresh filename:
   ssh-keygen -t ed25519 -f "$HOME/.ssh/jenkins-repo-read"
   Choose a strong passphrase. Decline overwrites. Protect the private file.
   In Jenkins choose SSH Username with private key, username git. Use the
   repository key in Private Key > Enter directly > Add. Supply its passphrase
   if set. Never paste the private key into this CLI, logs or chat.
4. Set a unique ID and save. For SSH add only the public .pub key under
   Bitbucket Repository settings > Access keys > Add key (read-only).
   For other providers use a read-only deploy key. Verify Git host keys in
   Manage Jenkins > Security > Git Host Key Verification Configuration.
5. Return to repository access. Choose E for HTTPS or S for SSH and enter
   the ID. Verify Configure > Pipeline > SCM before enabling the job.
""")


def cache_operator_key():
    while True:
        print("SSH login to the Jenkins host | separate from the Bitbucket deploy key")
        print("  [Enter] No key or unsure - use normal SSH login (password if allowed)")
        print("  [P] Password login only (if enabled on the host)")
        print("  [B] Switch to guided Bitbucket Cloud deploy key setup")
        print("  [I] Use a specific login key file without an SSH agent")
        print("  [K] Cache an existing operator login key until a chosen date")
        print("  [X] Back to Git access")
        choice = input("SSH login > ").strip().upper()
        if choice in ("", "N"):
            return None
        if choice in ("P", "B", "X"):
            return choice
        if choice not in ("I", "K"):
            continue
        print("Only use a key already authorized on this host. Agent clients can sign as you.")
        raw = input("Operator private key path (Enter if unsure, ! for menu): ").strip().strip('"')
        if not raw:
            return None
        if raw == "!":
            continue
        try:
            path = Path(raw).expanduser().resolve()
            if not path.is_file() or path.suffix.lower() == ".pub":
                print("No usable private key file. Press Enter for normal SSH login.")
                continue
            if choice == "I":
                return path
            from skill_vault import agent_lifetime
            ttl = agent_lifetime(input)
            if ttl and not terminal.run_external(["ssh-add", "-t", ttl, str(path)]).returncode:
                print("To unload early use ssh-add -d with the same local key path.")
                return path
        except (OSError, RuntimeError, ValueError):
            pass
        print("Could not cache that key. Press Enter for normal SSH login.")


def retry_address(host, hint, ask):
    print("SSH could not connect to", host, "| If the hostname does not resolve, use the VM IP.")
    print("Verify the address and SSH host key. Stop on a key mismatch.")
    try:
        ip = ipaddress.ip_address(hint)
        default = str(ip) if not ip.is_loopback and str(ip) != host else ""
    except ValueError:
        default = ""
    while True:
        label = "Jenkins SSH IP address or corrected hostname (! cancels)"
        answer = ask(label + (f" [{default}]" if default else "") + ": ").strip() or default
        if answer in ("", "!"):
            return ""
        if safe("ssh_host", answer):
            return answer
        print("Enter just the address without a URL, username or port.")


def remote_setup(hint=""):
    print("Unix controller | use a verified SSH host and an authorized operator with sudo.")
    print("Requires the reviewed Jenkins skill on the host, Python 3.11+, OpenSSH and SSH Credentials.")
    print("No service password, shell, sshd configuration or authorized_keys will be changed.")
    host = session.ask("ssh_host", "Trusted SSH IP address, hostname or alias (! cancels)", hint, automatic=False)
    if not host:
        return False
    user = input("Operator SSH username: ").strip()
    port = session.ask("ssh_port", "SSH port", "22", automatic=False)
    if (not safe("ssh_host", host)
            or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.-]*", user)
            or not re.fullmatch("[0-9]{1,5}", port) or not 1 <= int(port) <= 65535):
        raise Problem("Invalid SSH host, account or port.")
    session.remember("ssh_port", port)
    from skill_vault import login_run
    identity = cache_operator_key()
    ssh = ["ssh", "-o", "StrictHostKeyChecking=yes", "-o", "ForwardAgent=no",
           "-o", "ClearAllForwardings=yes", "-o", "ConnectTimeout=12", "-p", port]
    if identity == "X":
        return False
    if identity == "B":
        return "B"
    if identity == "P":
        ssh.extend(["-o", "PreferredAuthentications=password", "-o", "PubkeyAuthentication=no"])
    elif identity:
        ssh.extend(["-i", str(identity), "-o", "IdentitiesOnly=yes"])
    folder = (session.scope or {}).get("remote_dir", "/opt/jenkins-skill")
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", folder) or ".." in folder.split("/"):
        folder = "/opt/jenkins-skill"
    probe = "hostname && uname -s && id -un && id jenkins && /usr/bin/python3 --version && command -v ssh-keygen"
    probe += " && { test -f " + shlex.quote(folder.rstrip("/") + "/scripts/deploy_key.py") + " || exit 42; }"
    while True:
        dest = f"{user}@{host}"
        print("Read-only SSH check |", dest, "port", port)
        status = login_run(terminal.run_external,ssh + ["-T", dest, probe],dest,port,enabled=identity in (None,"","P")).returncode
        if status in (0, 42):
            session.remember("ssh_host", host)
            break
        if status != 255:
            raise Problem("Check the Jenkins account and prerequisites.")
        host = retry_address(host, hint, input)
        if not host:
            return False
    if status == 42:
        print("SSH connected. Jenkins deploy helper missing or inaccessible in", folder)
        print("[B] Guided Bitbucket setup without a server installation (Enter)")
        print("[D] Specify an existing helper folder    [X] Back")
        choice = input("Setup [B] > ").strip().upper()
        if choice in ("", "B"):
            return "B"
        if choice != "D":
            return False
    print("Verify the account and home with the Jenkins service owner. A nologin shell is OK.")
    print("Keep the helper in a trusted directory outside workspaces, writable only by administrators.")
    folder = session.ask("remote_dir", "Jenkins helper folder on server (B for guided Bitbucket, ! cancels)", "" if status == 42 else folder, automatic=False)
    if not folder:
        return False
    if folder.upper() == "B":
        return "B"
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", folder) or ".." in folder.split("/"):
        raise Problem("Invalid installation directory.")
    session.remember("remote_dir", folder)
    helper = shlex.quote(folder.rstrip("/") + "/scripts/deploy_key.py")
    command = "sudo -H -u jenkins -- /usr/bin/python3 -I -B " + helper
    print("Confirm the intended host, trusted helper ownership and service user before sudo.")
    print(command)
    print("The helper asks separately before key generation and credential storage.")
    if input(f"Type RUN {dest} to start the helper: ", completion="RUN " + dest) != "RUN " + dest:
        return False
    from terminal import reset
    reset()
    session.stage("submitted")
    if login_run(terminal.run_external,ssh + ["-tt", dest, command],dest,port,enabled=identity in (None,"","P")).returncode:
        raise Problem("Setup incomplete. Inspect Jenkins credentials before retrying.")
    return True


def guide(menu, client=None):
    while True:
        key = menu("Git access | independent of your Jenkins API login", {
            "C": "Pipeline checkout | identify, replace or remove credentials",
            "D": "Clean up verification jobs or obsolete jobs",
            "E": "Bitbucket REST API explorer / scoped API token",
            "B": "Bitbucket Cloud - generate a new deploy key via SSH (no existing deploy key needed)",
            "1": "Windows / any OS - add credentials manually without machine login",
            "2": "Unix - connect as operator and generate deploy key as jenkins",
            "0": "Return"})
        if key == "0":
            return
        if key in ("C","D"):
            from job_admin import administration
            administration(client,menu,key)
            continue
        if key == "E":
            script = Path(__file__).resolve().parents[2]/"bitbucket/scripts/cli.py"
            if not script.is_file() or script.resolve() != script:
                raise Problem("Install the sibling Bitbucket skill for API access.")
            if terminal.run_external([sys.executable, "-B", str(script), "--api"]).returncode:
                print("Bitbucket explorer stopped. Inspect pending changes before retrying.")
            continue
        if key == "2":
            result = remote_setup(client.parts.hostname if client else "")
            if result is True:
                return
            if result != "B":
                continue
            key = "B"
        if key == "B":
            from bitbucket_link import link
            if client is None:
                raise Problem("Connect to Jenkins first.")
            if link(client):
                return
        elif key == "1":
            manual()
