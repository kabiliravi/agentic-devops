# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Run over an interactive SSH terminal as the Linux Jenkins service user."""
import base64
import getpass
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import tempfile
import warnings
import xml.etree.ElementTree as ET


class Stop(Exception):
    pass


def ssh_credential(key, private, mark, repo):
    kind = "com.cloudbees.jenkins.plugins.sshcredentials.impl.BasicSSHUserPrivateKey"
    doc = ET.Element(kind)
    for tag, value in (("scope", "GLOBAL"), ("id", key), ("description", f"Bitbucket SSH checkout | {repo} | {key} | {mark}"),
                       ("username", "git")):
        ET.SubElement(doc, tag).text = value
    source = ET.SubElement(doc, "privateKeySource", {"class": kind + "$DirectEntryPrivateKeySource"})
    ET.SubElement(source, "privateKey").text = private
    return ET.tostring(doc, encoding="utf-8", xml_declaration=True)


def verify_controller(port, context):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", context + "/api/json?tree=quietingDown")
        reply = conn.getresponse()
        if reply.status not in (200, 401, 403) or not reply.getheader("X-Jenkins"):
            raise Stop("Cannot verify Jenkins on this local port. Check port and context path.")
    finally:
        conn.close()


def request(port, route, auth, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        conn.request("GET" if body is None else "POST", route, body,
                     {"Authorization": auth, "Content-Type": "application/xml"})
        reply = conn.getresponse()
        if body is not None:
            if reply.status not in (200, 201, 204, 302, 303):
                raise Stop(f"Jenkins HTTP {reply.status}. Inspect the credential store before retrying.")
            return
        if reply.status != 200 or not reply.getheader("X-Jenkins"):
            raise Stop(f"Jenkins HTTP {reply.status}. Verify local port, context and Credentials/View.")
        raw = reply.read(1048577)
        if len(raw) > 1048576:
            raise Stop("Credential inventory too large.")
        if "/whoAmI/api/json?" in route:
            if json.loads(raw).get("authenticated") is not True:
                raise Stop("Jenkins authentication failed.")
            return
        entries = json.loads(raw)["credentials"]
        return {entry["id"]: entry.get("description") for entry in entries}
    finally:
        conn.close()


def pair(home, label, repo, uid):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", label):
        raise Stop("Invalid label.")
    folder = home / ".ssh"
    if home.resolve() != home or home.stat().st_uid != uid or home.stat().st_mode & 0o022:
        raise Stop("Check Jenkins home ownership and write permissions.")
    if folder.is_symlink():
        raise Stop("Linked SSH folder refused.")
    folder.mkdir(mode=0o700, exist_ok=True)
    info = folder.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != uid or info.st_mode & 0o077:
        raise Stop("Jenkins .ssh must be private (0700) and owned by jenkins.")
    # One directory per credential. Atomic publication never replaces an existing key.
    dest = folder / ("bitbucket-" + label)
    if dest.is_symlink():
        raise Stop("Linked key directory refused.")
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            staging = Path(temp)/"pair"
            staging.mkdir(mode=0o700)
            subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", label,
                            "-f", str(staging/"id_ed25519")], stdin=subprocess.DEVNULL,
                           capture_output=True, check=True, timeout=20)
            (staging/"repository").write_text(repo, encoding="ascii")
            staging.rename(dest)
    if dest.stat().st_uid != uid or dest.stat().st_mode & 0o077:
        raise Stop("Unsafe key directory.")
    key = dest/"id_ed25519"
    pub = dest/"id_ed25519.pub"
    for path in (key, pub, dest/"repository"):
        meta = path.lstat()
        if (not stat.S_ISREG(meta.st_mode) or meta.st_uid != uid or meta.st_nlink != 1
                or meta.st_size > 8192 or meta.st_mode & (0o077 if path == key else 0o022)):
            raise Stop("Unsafe key files. No overwrite.")
    if (dest/"repository").read_text("ascii") != repo:
        raise Stop("Credential label reserved for a different repository. Choose a new ID.")
    public = pub.read_text("ascii").strip()
    derived = subprocess.run(["/usr/bin/ssh-keygen", "-y", "-f", str(key)],
                             stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=15)
    if (not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]+ " + re.escape(label), public)
            or derived.stdout.decode("ascii").split()[:2] != public.split()[:2]):
        raise Stop("Key mismatch. Inspect the Jenkins key directory.")
    return key, public


def shell_identity(home, label):
    """Offer an account-wide rule for Git only, without replacing existing files."""
    folder = home / ".ssh"
    config = folder / "config"
    rule = ("Match originalhost bitbucket.org,ssh.bitbucket.org user git\n"
            f"    IdentityFile ~/.ssh/bitbucket-{label}/id_ed25519\n"
            "    IdentitiesOnly yes\n")
    if config.is_symlink() or config.exists():
        print("Existing SSH config preserved. Use explicit key selection for repository checks.")
        return
    print("Optional shell clones | This rule selects the key for ALL Bitbucket Git repositories")
    print("under this Linux account. Skip for multiple deploy keys. Jenkins uses credentialsId.")
    print(rule)
    if input("Type CONFIG to create ~/.ssh/config, Enter skips: ").strip() != "CONFIG":
        return
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp) / "config"
        stage.write_text(rule, encoding="ascii")
        stage.chmod(0o600)
        os.link(stage, config)
    print("Created SSH config. Existing default keys were left in place.")


def run(repo, label, domain, port, expected, context):
    import pwd
    user = pwd.getpwuid(os.geteuid())
    if user.pw_name != "jenkins" or not user.pw_uid or socket.gethostname() != expected:
        raise Stop("Host or Jenkins service identity mismatch.")
    os.umask(0o077)
    home = Path(user.pw_dir)
    print("Verified", expected, "| jenkins |", home, "| repository", repo)
    print("Jenkins loopback API:", port, domain, "| deployment key", label)
    print("Confirm this port belongs to Jenkins. Use a temporary Jenkins API token, not the Linux password.")
    verify_controller(port, context)
    if "Vault" in globals():
        store = globals()["Vault"]
    else:
        from skill_vault import Vault as store
    print("This vault belongs to the VM's jenkins account. Jobs running as that account can access saved tokens.")
    vault = store("Jenkins host API login", [expected, port, context, domain])
    saved = vault.choose()
    if saved:
        login, token = saved
    else:
        login = input("Jenkins web user (Enter cancels): ").strip()
        if not login or ":" in login:
            raise Stop("Cancelled.")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            token = getpass.getpass("Jenkins API token (hidden): ")
    if not token:
        raise Stop("Cancelled.")
    auth = "Basic " + base64.b64encode((login + ":" + token).encode()).decode()
    listing = domain + "api/json?tree=credentials[id,description]"
    request(port, context + "/whoAmI/api/json?tree=authenticated", auth)
    entries = request(port, listing, auth)
    vault.verified(login, token)
    if label in entries and not (home/".ssh"/("bitbucket-" + label)).is_dir():
        raise Stop("ID already exists without a matching managed key. No overwrite.")
    print("Creates or reuses a persistent unencrypted Jenkins-owned key and an SSH credential.")
    print("Confirm trusted jobs, folder scope, backups and recovery. Revoking access breaks checkouts.")
    if input("Type GENERATE " + label + " to continue: ") != "GENERATE " + label:
        raise Stop("Cancelled.")
    key, public = pair(home, label, repo, user.pw_uid)
    mark = "SHA256:" + base64.b64encode(hashlib.sha256(base64.b64decode(public.split()[1])).digest()).decode().rstrip("=")
    print("Private key retained on host:", key, "| fingerprint", mark)
    if label not in entries:
        print("Creating Jenkins credential once. Check the store after interruption.")
        request(port, domain + "createCredentials", auth, ssh_credential(label, key.read_text("ascii"), mark, repo))
        entries = request(port, listing, auth)
    if entries.get(label) not in ("Bitbucket deploy " + mark, f"Bitbucket SSH checkout | {repo} | {label} | {mark}"):
        raise Stop("ID or fingerprint description mismatch. Inspect Jenkins. Nothing overwritten.")
    print("Verified Jenkins credential ID and stored fingerprint description.")
    try:
        shell_identity(home, label)
    except OSError:
        print("Could not create optional SSH config. Use explicit identity selection.")
    print("BITBUCKET_PUBLIC " + public, flush=True)


def main(args):
    try:
        run(*args)
    except Stop as exc:
        print(exc)
        sys.exit(3)
    except (Exception, KeyboardInterrupt):
        print("Check Jenkins loopback API, permissions, ssh-keygen and any existing key before retrying.")
        sys.exit(4)
