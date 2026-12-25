# SPDX-License-Identifier: GPL-3.0-or-later
"""Bridge authenticated Jenkins to the sibling Bitbucket Cloud skill."""
import hashlib
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile

from controller import Problem
from runtime import UI, Jump
from scm import ids


def provider():
    script = Path(__file__).resolve().parents[2]/"bitbucket/scripts/bitbucket_cloud.py"
    if not script.is_file() or script.resolve() != script:
        raise Problem("Install the bitbucket skill alongside jenkins in the same trusted checkout.")
    spec = importlib.util.spec_from_file_location("bitbucket_cloud", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def secure(client):
    if client.parts.scheme != "https" and client.parts.hostname not in ("127.0.0.1", "::1"):
        raise Problem("Private key transfer requires Jenkins HTTPS or a verified numeric loopback SSH tunnel. Reconnect first.")


def generate(label):
    tool = shutil.which("ssh-keygen")
    if not tool:
        raise Problem("Install OpenSSH Client or Git for Windows and reopen the terminal.")
    with tempfile.TemporaryDirectory(prefix="jenkins-deploy-") as tmp:
        key = Path(tmp)/"deploy"
        try:
            subprocess.run([tool, "-q", "-t", "ed25519", "-N", "", "-C", label, "-f", str(key)],
                           check=True, timeout=30, stdin=subprocess.DEVNULL, capture_output=True)
            public = key.with_suffix(".pub").read_text("ascii").strip()
            derived = subprocess.run([tool, "-y", "-f", str(key)], check=True, timeout=15,
                                     stdin=subprocess.DEVNULL, capture_output=True).stdout.decode("ascii")
            if derived.split()[:2] != public.split()[:2]:
                raise Problem("Generated public key does not match private key.")
            return public, key.read_text("ascii")
        except (OSError, subprocess.SubprocessError, UnicodeError):
            raise Problem("Key generation failed. Check OpenSSH and local key policy.") from None


def setup(c, api, ui, repo="", folder=None):
    from deploy_key import ssh_credential
    from workflow import job_path
    secure(c)
    if not c.auth:
        raise Problem("Use L to authenticate to Jenkins before linking Bitbucket.")
    if folder is None:
        name = ui.ask("Existing Jenkins folder, blank for controller-wide store")
        folder = job_path(name) if name else ""
    domain = folder + "credentials/store/" + ("folder" if folder else "system") + "/domain/_/"
    label = api.label_for(ui)
    exists = label in ids(c, domain)
    cloud = api.login(ui, repo)
    scope = c.url + "/" + domain
    tag = hashlib.sha256(f"{scope}|{label}|{cloud.repo}".encode()).hexdigest()
    saved = ui.home / (tag + ".pub")
    print("Jenkins", scope, "| SSH username git | ID", label)
    print("Bitbucket repository", cloud.repo, "| Read-only access key")
    if exists:
        if not saved.is_file() or saved.is_symlink() or saved.stat().st_size > 1024:
            raise Problem("Jenkins ID already exists without a local matching public receipt. Never overwrite it. Review or select another ID.")
        public = saved.read_text("ascii").strip()
        print("Existing ID. Local public receipt:", api.fingerprint(public))
        print("Confirm this Jenkins credential has not been replaced since provisioning.")
        if ui.ask("Type RESUME to verify or finish the upload") != "RESUME":
            return
    else:
        if any(row["label"] == label for row in cloud.keys()):
            raise Problem("Bitbucket label already exists. No Jenkins credential created.")
        if saved.exists() or saved.is_symlink():
            raise Problem("Previous public receipt exists. Inspect both stores and choose a fresh ID if needed.")
        print("Creates a temporary unencrypted key on this workstation. A crash may leave files.")
        print("Credential available to", "folder jobs and descendants." if folder else "jobs across the controller.")
        print("Verify scope, backup and recovery. Removing this credential can disrupt checkouts.")
        if ui.ask("Type GENERATE " + label + " to create and store the Jenkins key") != "GENERATE " + label:
            return
        public, private = generate(label)
        print("Generated Ed25519 fingerprint", api.fingerprint(public))
        with saved.open("x", encoding="ascii") as stream:
            stream.write(public + "\n")
        print("Public key receipt:", saved)
        ui.remember("pending", "jenkins")
        ui.event("jenkins_pending")
        try:
            code, _, _ = c.request(domain + "createCredentials", body=ssh_credential(label, private),
                                   mime="application/xml")
        finally:
            del private
        if code not in (200, 201, 204, 302, 303) or label not in ids(c, domain):
            raise Problem(f"HTTP {code}. Jenkins ID unverified. Inspect Jenkins before retrying.")
        ui.event("jenkins_verified")
    print("Jenkins credential ID present. Public key receipt:", saved)
    print("If upload stops, rerun with this same repository, store and ID.")
    if api.publish(ui, cloud, label, public):
        url = "ssh://git@bitbucket.org/" + cloud.repo + ".git"
        print("Use SSH URL", url, "| credentialsId", label)
        print("Verify Git host keys on the build agent. Existing HTTPS checkouts are unchanged.")
        return url, label


def link(c, repo="", folder=None, ui=None):
    api = provider()
    ui = ui or UI("bitbucket")
    try:
        if ui.data.get("pending"):
            print("Previous change incomplete. Checking existing entries before any new submission.")
        return setup(c, api, ui, repo, folder)
    except (api.KeyProblem, OSError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        raise Problem(str(exc) if isinstance(exc, api.KeyProblem) else "Check both stores before retrying.") from None
    except Jump:
        print("Cancelled. Verify any pending registration.")
