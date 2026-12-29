# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import re


def first(ui):
    content = document(ui,'Static INI inventory path')
    groups,hosts = set(),set()
    section = ''
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith(('#',';')):
            continue
        if line.startswith('['):
            require(line.endswith(']'),'Check INI group syntax.')
            section = line[1:-1]
            groups.add(section.split(':')[0])
        elif ':' not in section:
            hosts.add(line.split()[0])
    return [f'Groups: {len(groups)}. Host entries: {len(hosts)}.',
            'Ranges are not expanded. No inventory plugin or host contacted.']


def second(ui):
    text = document(ui,'Playbook YAML path')
    tasks = re.findall(r'(?m)^\s*-?\s*(?:ansible\.builtin\.)?(shell|command|raw)\s*:',text)
    return [f'Imperative module references: {len(tasks)}. Review idempotence.',
            'Rolling batch marker detected.' if 'serial:' in text else 'Review missing serial limit.',
            'Privilege escalation mentioned.' if 'become:' in text else 'No become marker.',
            'Static hints only. No playbook executed.']


def jenkins(ui):
    import hashlib
    import json
    import shlex
    import subprocess
    from pathlib import Path
    inventory = location(ui,"Trusted inventory on this control node",file=True)
    source = location(ui,"Approved public known_hosts file",file=True)
    target = ui.ask("Single inventory alias in jenkins_docker")
    require(re.fullmatch(r"[a-zA-Z0-9][\w.-]{0,150}",target) and target not in ("all","ungrouped","jenkins_docker"),
            "Use a single host alias.")
    expected = ui.ask("SHA256 hex digest from your approved file manifest")
    require(0<source.stat().st_size<=1048576,"Check trust file size.")
    content = source.read_bytes()
    require(b"PRIVATE KEY" not in content and hashlib.sha256(content).hexdigest()==expected,
            "Public source does not match the approved digest.")
    play = Path(__file__).resolve().parent.parent/"templates/08-jenkins-docker-prerequisites.yml"
    if not play.is_file():
        play = location(ui,"Path to exported 08-jenkins-docker-prerequisites.yml on the control node",file=True)
    require(hashlib.sha256(play.read_text("utf8").encode()).hexdigest()=="d77f52a79d62009b4628723c6e971fb4000622a5b7ad2fe523bb90df9fc0c181",
            "Use the exact reviewed Jenkins prerequisites playbook for this release.")
    argv = ["ansible-playbook","-i",str(inventory),str(play),"--limit",target,
            "--extra-vars",json.dumps(dict(approved_file=str(source),approved_sha256=expected))]
    print(shlex.join(argv))
    if ui.ask("Type CHECK to run syntax and check mode on "+target)!="CHECK":
        return ["Cancelled. No playbook executed."]
    for flag in ("--syntax-check","--check"):
        if subprocess.run(argv+[flag],timeout=180).returncode:
            return ["Stopped at "+flag+". Review inventory, SSH trust and privileges."]
    print("Creates missing system-wide SSH trust only. Review the full file and dry run.")
    if ui.ask("Type APPLY "+target+" to provision this host")!="APPLY "+target:
        return ["Check mode finished. No apply requested."]
    require(hashlib.sha256(source.read_bytes()).hexdigest()==expected,"File changed since review.")
    if subprocess.run(argv,timeout=300).returncode:
        return ["Apply unverified. Inspect host state before retrying."]
    return ["Playbook completed. Use Docker setup K to verify the host fingerprint and mount."]


if __name__ == '__main__':
    launch(__file__, {'J': ('Review Jenkins Docker host SSH trust provisioning', jenkins), 'A': ('Count static INI inventory groups and hosts', first), 'B': ('Review playbook task and rollout markers', second)})
