# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Isolated Jenkins SSH and SCP preflight. Never runs the application Pipeline."""
import re
import subprocess
import base64
import hashlib
import ssh_access
from controller import Problem
from terminal import ask


def pin(target, port):
    ssh_access.validate(target,port)
    host = target.split("@")[1]
    name = host if port=="22" else f"[{host}]:{port}"
    result = subprocess.run(["ssh-keygen","-F",name],capture_output=True,timeout=10)
    lines = []
    if result.returncode:
        raise Problem("Verify the host fingerprint and add it to known_hosts before the probe.")
    for row in result.stdout.decode("utf8","replace").splitlines():
        fields = row.split()
        if len(fields)<3 or row.startswith(("#","@")) or not re.fullmatch(
                r"ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(?:256|384|521)",fields[1]):
            continue
        blob = base64.b64decode(fields[2],validate=True)
        fingerprint = base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")
        print(name,fields[1],"SHA256:"+fingerprint)
        lines.append(" ".join([name,fields[1],fields[2]]))
    if not lines:
        raise Problem("No trusted host entry. Verify the server fingerprint on this workstation first.")
    return "\n".join(lines)


def pipeline(label, image, target, port, key, hosts, kind="file"):
    ssh_access.validate(target,port)
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}",label) or not re.fullmatch(r"[\w.-]{1,128}",key):
        raise Problem("Invalid label or credential ID.")
    if image and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/@:-]{0,190}",image):
        raise Problem("Invalid image reference.")
    encoded = base64.b64encode(hosts.encode()).decode()
    body = r"""withCredentials([file(credentialsId: 'KEY_ID', variable: 'SSH_IDENTITY')]) {
    sh '''#!/bin/sh
set -eu
umask 077
work=$(mktemp -d)
remote=
dest='DESTINATION'
runssh() {
  ssh -p PORT_NUMBER -i "$SSH_IDENTITY" -o BatchMode=yes -o IdentitiesOnly=yes -o IdentityAgent=none -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$work/hosts" -o GlobalKnownHostsFile=/dev/null -o ConnectTimeout=12 "$dest" "$@"
}
cleanup() {
  if [ -n "$remote" ]; then runssh "rm -f -- $remote/probe && rmdir -- $remote"; fi
  rm -f "$work/hosts" "$work/probe"
  rmdir "$work"
}
trap cleanup EXIT
printf %s 'HOST_KEYS' | base64 -d > "$work/hosts"
test "$(runssh id -un)" = 'ACCOUNT'
dir=$(runssh 'umask 077; mktemp -d /tmp/ssh-probe.XXXXXXXXXXXX')
case "$dir" in /tmp/ssh-probe.????????????) ;; *) exit 1 ;; esac
case "$dir" in *[!a-zA-Z0-9./-]*) exit 1 ;; esac
remote="$dir"
printf %s ok > "$work/probe"
scp -P PORT_NUMBER -i "$SSH_IDENTITY" -o BatchMode=yes -o IdentitiesOnly=yes -o IdentityAgent=none -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$work/hosts" -o GlobalKnownHostsFile=/dev/null "$work/probe" "$dest:$remote/probe"
test "$(runssh "cat $remote/probe")" = ok
echo "Verified SSH account and SCP transfer"
'''
}"""
    if kind=="sshUserPrivateKey":
        body = body.replace("file(credentialsId: 'KEY_ID', variable:", "sshUserPrivateKey(credentialsId: 'KEY_ID', keyFileVariable:")
    elif kind!="file":
        raise Problem("Unsupported deployment credential type.")
    values = dict(KEY_ID=key,DESTINATION=target,PORT_NUMBER=port,HOST_KEYS=encoded,ACCOUNT=target.split("@")[0])
    body = re.sub("|".join(values),lambda m:values[m[0]],body)
    if image:
        body = "docker.image('"+image+"').inside {\n"+body+"\n}"
    return "timeout(time: 3, unit: 'MINUTES') {\nnode('"+label+"') {\n"+body+"\n}\n}"


def run(c,folder,key,target,port,report=None,*,kind="file"):
    import probe
    from deployment import confirm
    from credential_manager import secure
    secure(c)
    print("Separate verification job | Jenkins must log in as",target,"and transfer a temporary file.")
    from node_picker import choose
    label = choose(c,report,linux=True)
    if not label:
        return
    image = ask("Trusted Docker image (Enter runs directly on agent) > ")
    hosts = pin(target,port)
    print("Verify all host fingerprints independently. A trusted agent and image can access the key.")
    print("Credential",key,"|",target,port,"| agent",label,"| image",image or "none")
    print("Writes a temporary SCP marker and removes it. Interrupted probes may leave temporary files.")
    confirm("TRUST",target+":"+port)
    script = pipeline(label,image,target,port,key,hosts,kind)
    return probe.submit(c,label,script,["SSH","SCP",key,target],required_folder=folder)
