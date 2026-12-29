# SPDX-License-Identifier: GPL-3.0-only
"""Read-only source audit and explicit local Jenkins incident export."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile

import terminal
from runtime import ui

PATH = "/etc/ssh/ssh_known_hosts"


def audit(root):
    if not root.is_dir():
        raise ValueError("Choose a local pipeline checkout.")
    rows = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [n for n in dirs if not n.startswith(".") and n not in ("node_modules","build")
                   and (Path(folder)/n).resolve()==Path(folder)/n]
        for name in sorted(files):
            if "jenkinsfile" not in name.lower():
                continue
            path = Path(folder)/name
            if path.resolve()!=path or not path.is_file() or path.stat().st_size>1048576:
                continue
            lines = path.read_text("utf8",errors="replace").splitlines()
            sources = [str(i) for i,line in enumerate(lines,1) if PATH in line]
            if not sources:
                continue
            ssh = any(re.search(r"\b(?:ssh|scp|rsync)\s",line) for line in lines)
            rows.append(f"{path.relative_to(root)} | lines {','.join(sources)} | SSH transfer markers: {ssh}")
    return rows


def split_report(text):
    match = re.search(r"(?m)^[\w .-]{1,64} / [\w./:-]{1,128}$",text)
    if not match:
        return "See combined session in 03-analysis-and-recovery.md",text
    reply,_,refs = text[match.start():].partition("\n## Reference excerpts")
    return text[:match.start()]+"\n"+refs, reply


def export(job,number,state,full,findings,report="",root=None):
    from skill_ai import chat_folder, chat_text
    folder = root or chat_folder().parent/"incidents"
    folder.mkdir(mode=0o700,exist_ok=True)
    if not ui.private(folder) or (folder/".git").exists():
        raise ValueError("Private incident folder required.")
    target = Path(tempfile.mkdtemp(prefix=f"build-{int(number)}-",dir=folder))
    def write(name,content):
        with (target/name).open("x",encoding="utf8",newline="\n") as out:
            out.write(content)
    prompt,analysis = split_report(chat_text(report)) if report else (
        "No AI report selected.", "\n".join(findings) or "Inspect the masked console.")
    write("01-masked-console.log","\n".join(full)+"\n")
    write("02-user-prompt-and-context.md",prompt)
    write("03-analysis-and-recovery.md",analysis)
    write("04-analysis-and-recovery.txt",analysis)
    write("05-incident-metadata.json",json.dumps(dict(job=job,build=number,result=state,
          exported=datetime.now(timezone.utc).isoformat(),masked=True,report_supplied=bool(report)),indent=2))
    write("06-diagnostic-summary.log","\n".join([f"{job} #{number} {state}",*findings]))
    for name in ("07-jenkins-docker-preflight.sh","08-jenkins-docker-prerequisites.yml"):
        write(name,(Path(__file__).parent.parent/"templates"/name).read_text("utf8"))
    return target


def repair(job,number,state,full,findings,menu):
    from runtime import open_setup
    while True:
        action = menu(f"Docker bind repair | {job} #{number}",{
            "A":"Audit local Jenkinsfiles for shared SSH mounts",
            "D":"Open Docker setup on the verified daemon host | choose K there",
            "E":"Export masked console, optional AI report and automation templates",
            "P":"Show preflight, verification and rollback steps",
            "0":"Back without rebuilding"})
        if action=="0":
            return
        try:
            if action=="A":
                root = terminal.ask("Absolute local pipeline checkout > ").strip().strip('"')
                if root and Path(root).is_absolute():
                    rows = audit(Path(root).resolve(strict=True))
                    ui.show_help("SSH mount references | verify the checkout revision",
                                 "\n".join(rows) or "No literal path found. Review shared libraries and dynamic arguments.")
            elif action=="D":
                print("Use the actual Linux Docker daemon host, which can differ from the controller.")
                open_setup("docker-setup")
            elif action=="P":
                ui.show_help("Before retrying", """Confirm the exact revision, Docker context and execution node.
Use D, then K. Obtain an independently approved system trust file and host fingerprint.
For an incorrect source, review the pipeline with its owner. Keep SSH verification enabled.
Run the exported preflight on the same Linux node before entering the Docker agent.
Only after verification return to R, review parameters and authorize one rebuild.
Check the new build and SSH stage. Revert reviewed source changes or ask the host owner
to restore the previous managed configuration if verification fails.""")
            elif action=="E":
                if not full:
                    print("Retrieve the exact build console before exporting.")
                    continue
                value = terminal.ask("Absolute AI Markdown report path for this build, Enter skips > ").strip().strip('"')
                report = ""
                if value:
                    path = Path(value)
                    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
                            or path.suffix.lower()!=".md" or path.stat().st_size>4194304):
                        raise ValueError("Select a regular Markdown report up to 4 MiB.")
                    report = path.read_text("utf-8-sig")
                    if not report.startswith("# AI session | jenkins"):
                        raise ValueError("Expected a Jenkins AI session export.")
                    builds = re.findall(r"(?i)build[- #]+(\d+)",report)
                    if builds and str(number) not in builds:
                        raise ValueError("Check the report build number.")
                print("Plaintext incident files may contain sensitive details. Verify the report and job match.")
                if terminal.ask(f"Type EXPORT {number} to save locally > ")!=f"EXPORT {number}":
                    continue
                folder = export(job,number,state,full,findings,report)
                print("Incident saved:",folder)
                files = sorted(folder.iterdir())
                while True:
                    # Letter keys avoid collisions with the Jenkins inventory shortcuts.
                    pick = dict(zip("ABCDEFGH",files))
                    key = menu(str(folder),{**{k:p.name for k,p in pick.items()},"0":"Return"})
                    if key=="0":
                        break
                    file = pick[key]
                    ui.show_help(file.name,str(file)+"\n\n"+file.read_text("utf8"))
        except (OSError,ValueError) as error:
            print("Check input, host and private folder permissions.",type(error).__name__)
