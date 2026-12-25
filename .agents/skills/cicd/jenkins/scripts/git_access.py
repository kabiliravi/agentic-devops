# SPDX-License-Identifier: GPL-3.0-or-later
"""Keep workstation SSH, Jenkins authentication and repository checkout separate."""
import re
from terminal import ask as input
import shlex
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from controller import Problem, normalize
from session import session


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
   Repository settings > Access tokens: x-token-auth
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
    print("Use a separate operator key already enrolled by your SSH administrator.")
    print("Without one, decline and use the normal SSH login prompt if the server permits it.")
    print("Optional | cache an existing operator login key in your local SSH agent for one hour.")
    print("Processes with agent access could sign as you. No password or Git deploy key is saved.")
    if input("Cache your operator key? [y/N] ").strip().lower() != "y":
        return
    path = Path(input("Existing operator private key path: ").strip().strip('"')).expanduser()
    if not path.is_file() or path.suffix == ".pub":
        raise Problem("Choose an existing operator key file.")
    path = path.resolve()
    if subprocess.run(["ssh-add", "-t", "3600", str(path)]).returncode:
        raise Problem("Agent unavailable or timed cache unsupported. Retry without caching.")
    print("To unload early use ssh-add -d with the same local key path.")
    return path


def remote_setup():
    print("Unix controller | use a verified SSH host and an authorized operator with sudo.")
    print("Requires the reviewed Jenkins skill on the host, Python 3.11+, OpenSSH and SSH Credentials.")
    print("No service password, shell, sshd configuration or authorized_keys will be changed.")
    host = session.ask("ssh_host", "Trusted SSH alias or hostname (! cancels)", automatic=False)
    if not host:
        return False
    session.remember("ssh_host", host)
    user = input("Operator SSH username: ").strip()
    port = session.ask("ssh_port", "SSH port", "22", automatic=False)
    if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", host)
            or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.-]*", user)
            or not re.fullmatch("[0-9]{1,5}", port) or not 1 <= int(port) <= 65535):
        raise Problem("Invalid SSH host, account or port.")
    session.remember("ssh_port", port)
    identity = cache_operator_key()
    ssh = ["ssh", "-o", "StrictHostKeyChecking=yes", "-o", "ForwardAgent=no",
           "-o", "ClearAllForwardings=yes", "-o", "ConnectTimeout=12", "-p", port]
    if identity:
        ssh.extend(["-i", str(identity), "-o", "IdentitiesOnly=yes"])
    dest = f"{user}@{host}"
    print("Read-only SSH check |", dest, "port", port)
    probe = "hostname && uname -s && id -un && id jenkins && /usr/bin/python3 --version && command -v ssh-keygen"
    if subprocess.run(ssh + ["-T", dest, probe]).returncode:
        raise Problem("Check host trust, operator login, Jenkins account and prerequisites.")
    print("Verify the account and home with the Jenkins service owner. A nologin shell is OK.")
    print("Keep the helper in a trusted directory outside workspaces, writable only by administrators.")
    folder = session.ask("remote_dir", "Absolute Jenkins skill folder on server", "/opt/jenkins-skill", automatic=False)
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", folder) or ".." in folder.split("/"):
        raise Problem("Invalid installation directory.")
    session.remember("remote_dir", folder)
    helper = shlex.quote(folder.rstrip("/") + "/scripts/deploy_key.py")
    command = "sudo -H -u jenkins -- /usr/bin/python3 -I -B " + helper
    print("Confirm the intended host, trusted helper ownership and service user before sudo.")
    print(command)
    print("The helper asks separately before key generation and credential storage.")
    if input(f"Type RUN {dest} to start the helper: ") != "RUN " + dest:
        return False
    from terminal import reset
    reset()
    session.stage("submitted")
    if subprocess.run(ssh + ["-tt", dest, command]).returncode:
        raise Problem("Setup incomplete. Inspect Jenkins credentials before retrying.")
    return True


def guide(menu, client=None):
    while True:
        key = menu("Git access | independent of your Jenkins API login", {
            "B": "Bitbucket Cloud - create Jenkins SSH credential and add repository key",
            "1": "Windows / any OS - add credentials manually without machine login",
            "2": "Unix - connect as operator and generate deploy key as jenkins",
            "0": "Return"})
        if key == "0":
            return
        if key == "B":
            from bitbucket_link import link
            if client is None:
                raise Problem("Connect to Jenkins first.")
            if link(client):
                return
        elif key == "1":
            manual()
        elif remote_setup():
            return
