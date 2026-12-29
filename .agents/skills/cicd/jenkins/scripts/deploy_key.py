# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Run on the Unix Jenkins host under its unprivileged service identity."""
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from controller import Controller, Problem
from scm import ids
from workflow import job_path


def ssh_credential(key, private):
    kind = "com.cloudbees.jenkins.plugins.sshcredentials.impl.BasicSSHUserPrivateKey"
    doc = ET.Element(kind)
    for tag, value in (("scope", "GLOBAL"), ("id", key), ("description", "SSH Git checkout | read-only deploy key | "+key),
                       ("username", "git")):
        ET.SubElement(doc, tag).text = value
    source = ET.SubElement(doc, "privateKeySource", {"class": kind + "$DirectEntryPrivateKeySource"})
    ET.SubElement(source, "privateKey").text = private
    return ET.tostring(doc, encoding="utf-8", xml_declaration=True)


def provision(c, folder, key):
    domain = folder + "credentials/store/" + ("folder" if folder else "system") + "/domain/_/"
    if key in ids(c, domain):
        raise Problem("ID already present. No overwrite.")
    print("Destination", c.url + "/" + domain, "| ID", key)
    print("Available to", "this folder and descendants" if folder else "jobs across the controller")
    print("Creates a temporary unencrypted Ed25519 key in a private directory and stores it")
    print("in Jenkins. Local files are removed on normal exit. Crashes may leave a copy.")
    print("Confirm access controls and recovery. Revoking repository access breaks checkouts.")
    if input(f"Type GENERATE {key} to generate and store it: ") != "GENERATE " + key:
        raise Problem("Cancelled before generation.")
    with tempfile.TemporaryDirectory(prefix="jenkins-deploy-") as tmp:
        path = Path(tmp) / "deploy"
        result = subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", key,
                                 "-f", str(path)], stdin=subprocess.DEVNULL)
        if result.returncode:
            raise Problem("Key generation failed. Check OpenSSH and local key policy.")
        pub = path.with_suffix(".pub").read_text(encoding="ascii").strip()
        if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]+ " + re.escape(key), pub):
            raise Problem("Unexpected public key format.")
        payload = ssh_credential(key, path.read_text(encoding="ascii"))
        print("Submitting once. Inspect the credential store after any interruption.")
        code, _, _ = c.request(domain + "createCredentials", body=payload, mime="application/xml")
        if code not in (200, 201, 204, 302, 303) or key not in ids(c, domain):
            raise Problem(f"HTTP {code}. ID unverified. Inspect the store before retrying.")
    print("Verified Jenkins credential ID", key)
    print("Copy this PUBLIC key now to Bitbucket > Repository settings > Access keys > Add key.")
    print(pub)
    print("Use read-only access. Verify the git host key independently before checkout.")
    print("Return to repository access > S and enter the credential ID.")


def main():
    import pwd
    if os.geteuid() == 0 or pwd.getpwuid(os.geteuid()).pw_name != "jenkins":
        raise Problem("Run as the Unix jenkins service user, never root.")
    print("Service user jenkins on", socket.gethostname())
    c = Controller(input("Local Jenkins URL [http://127.0.0.1:8080]: ").strip() or "http://127.0.0.1:8080")
    if not c.allows_token:
        raise Problem("Use numeric loopback HTTP or verified HTTPS.")
    c.health()
    print("Use a temporary Jenkins API token with credential View/Create access.")
    c.login()
    name = input("Existing Jenkins folder (blank for controller-wide store): ").strip()
    key = input("New credential ID: ").strip()
    if not re.fullmatch("[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", key):
        raise Problem("Use a simple unique credential ID.")
    provision(c, job_path(name) if name else "", key)


if __name__ == "__main__":
    try:
        main()
    except Problem as error:
        print("Stopped |", error)
        sys.exit(1)
    except (EOFError, KeyboardInterrupt, OSError, ValueError, KeyError, TypeError):
        print("Setup incomplete. Inspect the Jenkins store before retrying.")
        sys.exit(1)
