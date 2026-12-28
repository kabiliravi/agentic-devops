# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Linux SSH deployment wizard for Secret file bindings."""
import base64
import hashlib
import os
from pathlib import Path
import re
import shlex
import subprocess
import xml.etree.ElementTree as ET

from controller import Problem
from credential_repair import parent, inspect_ids
from terminal import ask, run_external

KIND = "org.jenkinsci.plugins.plaincredentials.impl.FileCredentialsImpl"
ID = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}"
USER = r"[A-Za-z_][A-Za-z0-9_-]{0,31}"
TARGET = USER + r"@[A-Za-z0-9][A-Za-z0-9.-]{0,252}"


def discover(report):
    found = {}
    for name, text, _ in report.groovy:
        for m in re.finditer(r"\bfile\s*\(([^()]{1,1500})\)", text):
            cred = re.search(r"""credentialsId\s*:\s*['"]([\w.-]+)['"]""", m[1])
            var = re.search(r"""variable\s*:\s*['"](\w+)['"]""", m[1])
            if not cred or not var or not re.fullmatch(ID, cred[1]):
                continue
            for line in text[m.end():].splitlines():
                if "withCredentials" in line:
                    break
                if not re.search(r'\b(?:ssh|scp)\s+-i\s+["]?\$\{?' + re.escape(var[1]) + r'\b', line):
                    continue
                dest = re.search(r"(?<![\w.-])(" + TARGET + r")(?=[:\s])", line)
                if dest:
                    found[(cred[1], dest[1])] = (name, text, m.start(1)+cred.start(1))
    return found


def confirm(verb, value):
    phrase = verb + " " + value
    if ask("Type " + phrase + " (Tab completes, Enter cancels) > ", completion=phrase) != phrase:
        raise Problem("Cancelled.")


def location(target, key):
    suffix = hashlib.sha256((target + "/" + key).encode()).hexdigest()[:20]
    folder = Path.home().resolve()/".ssh"
    if folder.is_symlink() or folder.resolve() != folder:
        raise Problem("Check the SSH directory.")
    return folder/("jenkins-deploy-" + suffix)


def generate(path):
    if any((base/".git").exists() for base in path.parents):
        raise Problem("Cannot generate a key inside Git.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(os.path.lexists(str(path)+ext) for ext in ("", ".pub")):
        raise Problem("Key already exists. Choose reuse or rotate instead.")
    print("Persistent key without a passphrase for unattended SSH.", path)
    confirm("GENERATE", path.name)
    if subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-C","jenkins-deploy","-f",str(path)],
                      stdin=subprocess.DEVNULL, timeout=30).returncode:
        raise Problem("Key generation failed.")


def identity(path):
    if not path.is_absolute() or path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise Problem("Select a regular private key file by absolute path.")
    if any((base/".git").exists() for base in path.parents):
        raise Problem("Select a private key outside Git working trees.")
    if os.name != "nt" and (path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077):
        raise Problem("SSH key must be private to this OS account.")
    data = path.read_bytes()
    result = subprocess.run(["ssh-keygen","-y","-P","","-f",str(path)], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=15)
    fields = result.stdout.split()
    if result.returncode or len(fields)<2 or fields[0] not in (b"ssh-ed25519",b"ssh-rsa") or data != path.read_bytes():
        raise Problem("Expected an unchanged, unencrypted deployment SSH key.")
    blob = base64.b64decode(fields[1], validate=True)
    fingerprint = base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")
    return data, b" ".join(fields[:2]).decode("ascii"), "SHA256:" + fingerprint


def connect(target, command, path=None):
    if not re.fullmatch(TARGET,target):
        raise Problem("Invalid SSH target.")
    opts = ["ssh","-F","none","-p","22","-o","ConnectTimeout=12","-o","ForwardAgent=no"]
    if path:
        opts += ["-T","-o","StrictHostKeyChecking=yes","-o","BatchMode=yes","-o","IdentitiesOnly=yes",
                 "-o","IdentityAgent=none","-o","PreferredAuthentications=publickey","-i",str(path)]
    else:
        print("Verify first-use host fingerprint against the QA console before accepting.")
        opts += ["-t","-o","StrictHostKeyChecking=ask"]
    if run_external(opts+[target,command], timeout=120).returncode:
        raise Problem("SSH failed. Verify host trust, account, port 22 and key permissions.")


def authorize(target, public, fingerprint):
    user, host = target.split("@")
    operator = ask("Existing QA SSH account with sudo (Enter uses target account) > ") or user
    if not re.fullmatch(USER,operator):
        raise Problem("Invalid operator account.")
    print("Grant persistent shell access to", target, fingerprint, "using", operator)
    print("Appends a public key to authorized_keys. Root access grants full host control.")
    confirm("AUTHORIZE", target)
    script = r'''set -eu
umask 077
cd "$HOME"
test ! -L .ssh
mkdir -p .ssh
cd .ssh
test ! -L authorized_keys
touch authorized_keys
test -f authorized_keys
if grep -Fq "$1" authorized_keys; then echo "Key already present"
else
  test "$?" = 1
  printf '\n%s jenkins-deploy\n' "$1" >> authorized_keys
fi'''
    prefix = "" if user == operator else "sudo -H -u " + user + " -- "
    connect(operator+"@"+host,prefix+"sh -c "+shlex.quote(script)+" sh "+shlex.quote(public))


def secure(c):
    if not c.auth or not (c.parts.scheme == "https" or c.parts.hostname in ("127.0.0.1","::1")):
        raise Problem("Sign in through HTTPS or a verified Jenkins SSH loopback tunnel. Remote HTTP blocked.")


def publish(c, folder, key, data, fingerprint):
    secure(c)
    if key in inspect_ids(c, folder):
        raise Problem("ID already visible. No overwrite. Verify its kind or rotate using a new ID.")
    domain = folder + "credentials/store/" + ("folder" if folder else "system") + "/domain/_/"
    print("Secret file", key, fingerprint, "on", c.url, "|", folder or "controller-wide")
    print("Jobs in scope can use this key. Confirm trust, backups and recovery.")
    confirm("STORE", key)
    root = ET.Element(KIND)
    for tag, value in (("scope","GLOBAL"),("id",key),("fileName","deploy_key"),
                       ("description","Deployment " + fingerprint),("secretBytes",base64.b64encode(data).decode())):
        ET.SubElement(root,tag).text = value
    code, _, _ = c.request(domain+"createCredentials", body=ET.tostring(root,encoding="utf-8"), mime="application/xml")
    if code not in (200,201,204,302,303):
        raise Problem(f"HTTP {code}. Check Credentials/Create and Plain Credentials plugin. Verify before retrying.")
    rows = c.read(domain,"credentials[id,_class,description]").get("credentials") or []
    if not any(row.get("id")==key and row.get("_class")==KIND and row.get("description")=="Deployment "+fingerprint for row in rows):
        raise Problem("Write unverified. Check ID, Secret file type and fingerprint description before retrying.")
    print("Verified Secret file metadata. Jenkins agent SSH access still needs verification.")


def review(text, report):
    for hint in report.findings:
        print(hint)
    for pattern, advice in [
        (r"StrictHostKeyChecking[ =]+no", "Pin the verified host key in the agent and use strict host checking."),
        (r"root@", "Prefer a dedicated deploy account with limited permissions."),
        (r"chmod -R", "Restrict permission changes to required scripts."),
        (r"-f systemctl", "Wait for service stop and start. Check health and keep rollback artifacts."),
        (r"run-unit-tests", "Verify the test script propagates failure before deployment.")]:
        if re.search(pattern, text):
            print(advice)


def offer(report, menu):
    matches = [(key, host) for key, host in discover(report) if key in report.bindings]
    if matches:
        title = "Missing Secret file | " + " | ".join(key+" -> "+host+" port 22" for key,host in matches)
        return menu(title, {"E":"Start guided SSH repair now", "P":"Review pipeline and credential scope first", "0":"Skip repair"})
    return menu("Missing credential | "+", ".join(sorted(report.bindings)), {
        "W":"Inspect Jenkins workspace for deployment target",
        "S":"Select local Jenkinsfile at the build revision",
        "0":"Skip repair and review diagnostics"})


def wizard(c, path, report, menu, guided=False):
    matches = discover(report)
    if guided:
        matches = {pair:value for pair,value in matches.items() if pair[0] in report.bindings}
    if not matches:
        print("Choose W for workspace or S for local Jenkinsfile first. Requires literal file binding and ssh/scp -i target.")
        return
    pairs = list(matches)
    for i, (key, target) in enumerate(pairs,1):
        print(i, key, target, "|", "missing in build" if key in report.bindings else "source reference")
    choice = "1" if len(pairs)==1 else ask("Binding number > ")
    if choice not in {str(n+1) for n in range(len(pairs))}:
        return
    original, target = pairs[int(choice)-1]
    name, text, offset = matches[(original,target)]
    key = original
    folder = parent(path)
    selected = None
    review(text, report)
    print("Verify target and key against trusted inventory. Existing login required. Port 22.")
    while True:
        action = "W" if guided else menu("Deployment SSH | "+target+" | "+key, {
            "W":"Guided setup | key, authorization, SSH test and Secret file",
            "V":"Check visible Jenkins IDs", "G":"Generate dedicated key", "I":"Select existing key",
            "A":"Authorize selected public key", "T":"Test selected SSH key",
            "C":"Test and create Jenkins Secret file", "R":"Stage rotation under a new ID",
            "P":"Review Pipeline risks", "0":"Back"})
        guided = False
        if action=="0":
            return
        try:
            if action=="P":
                review(text, report)
                continue
            if not c.auth or not (c.parts.scheme == "https" or c.parts.hostname in ("127.0.0.1","::1")):
                print("Return to Jenkins login. Choose S for an SSH tunnel or H for HTTPS, then sign in and reopen J.")
                ask("Enter to return to diagnostics > ")
                return
            if action=="R":
                new = ask("New credential ID (Enter cancels) > ")
                if not re.fullmatch(ID,new) or new==original or new in inspect_ids(c,folder):
                    raise Problem("Choose a new unused ID.")
                key, selected = new, None
                print("Old access retained. Finish W and review the binding change before retiring the old key.")
                continue
            if action in ("W","V","C"):
                exists = key in inspect_ids(c,folder)
                print(key, "visible, verify kind and scope" if exists else "not visible in default domains")
                if action=="V" or exists:
                    continue
            if action=="W":
                print("Step 1 | Use I if you have the QA login key. G creates a separate key that needs authorization.")
                pick = menu("Deployment private key",{"I":"Use existing key or resume","G":"No key yet | generate and authorize","0":"Back"})
                if pick=="0":
                    continue
            else:
                pick = action
            if pick in ("G","I"):
                selected = None
                candidate = location(target,key)
                if pick=="G":
                    generate(candidate)
                else:
                    raw = ask(f"Absolute private key path [{candidate}] > ").strip('"')
                    if raw:
                        candidate = Path(raw).expanduser()
                fingerprint = identity(candidate)[2]
                print("Selected", candidate, fingerprint)
                selected = (candidate,fingerprint)
                if action!="W":
                    continue
            if not selected:
                raise Problem("Choose G or I first.")
            candidate, fingerprint = selected
            data, public, actual = identity(candidate)
            if actual != fingerprint:
                raise Problem("Key changed. Select it again.")
            if action=="A" or (action=="W" and (pick=="G" or ask("Step 2 | Append public key on QA? [y/N] > ").lower()=="y")):
                authorize(target,public,actual)
            print("Step 3 | Testing selected key from this machine",target,actual)
            confirm("TEST",target)
            connect(target,'test "$(id -un)" = '+target.split("@")[0]+" && id -un && hostname",candidate)
            print("SSH command succeeded. Verify account and hostname above.")
            if action in ("W","C"):
                print("Step 4 | Review Jenkins storage and verify metadata")
                publish(c,folder,key,data,actual)
                if key!=original:
                    print("Review binding change in", name, "line", text.count("\n",0,offset)+1, original,"->",key)
                    print("Keep old access until the new binding passes agent verification. Retire old access separately.")
                print("No build submitted. Resolve failed tests before deploying.")
        except Problem as exc:
            print("Stopped |",exc)
        except (ValueError,OSError,subprocess.SubprocessError):
            print("Check SSH tools, file permissions and connection. Verify prior changes before retrying.")
