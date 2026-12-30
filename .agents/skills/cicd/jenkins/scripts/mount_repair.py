# SPDX-License-Identifier: GPL-3.0-only
"""Read-only source audit and explicit local Jenkins incident export."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
import shutil
import subprocess

import terminal
from runtime import ui

PATH = "/etc/ssh/ssh_known_hosts"


def scan(root):
    if root.is_file():
        if "jenkinsfile" not in root.name.lower() or root.stat().st_size > 1048576:
            raise ValueError("Select a Jenkinsfile up to 1 MiB or its checkout directory.")
        candidates = [(root.parent, [], [root.name])]
        root = root.parent
    else:
        candidates = os.walk(root)
    if not root.is_dir():
        raise ValueError("Choose a local pipeline checkout.")
    rows = []
    for folder, dirs, files in candidates:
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
            label = ascii(str(path.relative_to(root)))[1:-1]
            summary = f"{label} | lines {','.join(sources)} | SSH transfer markers: {ssh}"
            hints = {}
            for field, pattern in (
                ("image", r"""(?m)^\s*image\s+['"]([A-Za-z0-9][A-Za-z0-9_./:@-]{0,254})['"]"""),
                ("user", r"""(?:^|[\s'"])(?:-u|--user)\s+([A-Za-z0-9_.:-]+)(?=\s|['"])"""),
                ("host", r"""\b(?:ssh|scp|rsync)[ \t]+[^\n]{0,4096}?[\w.-]{1,64}@([A-Za-z0-9][A-Za-z0-9.-]{0,252})(?=[:\s'"])""")):
                values = set(re.findall(pattern, "\n".join(lines)))
                if len(values) == 1:
                    hints[field] = values.pop()
            rows.append((summary, hints))
    return rows


def audit(root):
    return [label for label, _ in scan(root)]


def review(rows, job, number):
    import skill_ai
    lines = [f"{len(rows)} matching Jenkinsfiles | {PATH}",
             "One missing file can block multiple jobs. Matches do not prove a shared daemon.",
             "Verify the checkout revision. Q returns to selection."]
    lines += [f"{i}. {label}" for i, (label, _) in enumerate(rows, 1)]
    if not rows:
        lines.append("No literal reference found. Check shared libraries and dynamic arguments.")
    if ui.VT:
        with ui.screen():
            ui.reader(f"SSH mount impact | {job} #{number}", lines, ui.key,
                      assistant=lambda cursor: skill_ai.log_session("jenkins", None, lines, cursor))
    else:
        print(*lines, sep="\n")
    if not rows:
        return {}
    raw = terminal.ask("Jenkinsfile number for repair hints, Enter skips > ").strip()
    if not raw:
        return {}
    if not re.fullmatch("[0-9]{1,8}", raw) or not 1 <= int(raw) <= len(rows):
        raise ValueError("Choose a listed number. Use V to reopen results.")
    label, hints = rows[int(raw)-1]
    print(label, "| Unverified suggestions:", hints or "Enter details on the daemon.")
    if terminal.ask("Type USE to carry these suggestions to Docker setup, Enter skips > ") == "USE":
        return hints
    return {}


def discover_job(job, workspace=None):
    """Inspect only an exact job-named file at a sibling Git checkout root."""
    name = job.rsplit("/", 1)[-1]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,180}", name):
        return None
    try:
        if workspace is None:
            repo = next((p for p in Path(__file__).resolve().parents if (p/".git").exists()), None)
            if not repo or repo.parent == repo.parent.parent:
                return None
            workspace = repo.parent
        candidates = []
        for folder in workspace.iterdir():
            try:
                if folder.name.startswith(".") or not folder.is_dir() or folder.resolve() != folder:
                    continue
                path = folder/(name + ".Jenkinsfile")
                if (folder/".git").exists() and path.is_file() and path.resolve() == path:
                    candidates.append(path)
            except (OSError, RuntimeError):
                # Unrelated sibling checkouts may be restricted to another user.
                continue
        if len(candidates) == 1:
            rows = scan(candidates[0])
            if rows:
                return candidates[0], rows
    except (ValueError, OSError, RuntimeError):
        pass
    return None


def workstation_pin(host):
    """Suggest only a single previously recorded, exact host key. No network."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", host):
        return None
    try:
        path = Path.home()/".ssh/known_hosts"
        exe = shutil.which("ssh-keygen")
        if not exe or not path.is_file() or path.resolve() != path:
            return None
        result = subprocess.run([exe, "-F", host, "-f", str(path)], capture_output=True, timeout=5)
        matches = [line.split() for line in result.stdout.splitlines() if line and not line.startswith(b"#")]
        if result.returncode or len(matches) != 1:
            return None
        parts = matches[0]
        if len(parts) < 3 or not (parts[0].startswith(b"|1|") or host.encode() in parts[0].split(b",")):
            return None
        info = subprocess.run([exe, "-E", "sha256", "-lf", "-"],
                              input=b" ".join(parts[1:3])+b"\n", capture_output=True, timeout=5)
        fields = info.stdout.split()
        if not info.returncode and len(fields)>1 and re.fullmatch(rb"SHA256:[A-Za-z0-9+/]{43}",fields[1]):
            return fields[1].decode("ascii")
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def launch_guide(hints):
    hints = dict(hints)
    pin = workstation_pin(hints.get("host",""))
    if pin:
        print("Workstation known_hosts entry for", hints["host"], pin)
        print("Use only if independently verified earlier and approved for system-wide use.")
        if terminal.ask("Type PIN to compare this fingerprint, Enter for other sources > ").strip()=="PIN":
            hints["fingerprint"] = pin
    from runtime import open_setup
    name = "SKILL_BIND_HINTS"
    previous = os.environ.get(name)
    try:
        os.environ[name] = json.dumps(hints)
        open_setup("docker-setup")
    finally:
        if previous is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = previous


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
    results, hints = None, {}
    while True:
        action = menu(f"Docker bind repair | {job} #{number}",{
            "G":"Guided fix | connect to Docker host, verify SSH key and test mount",
            "A":"Optional impact check | choose a Jenkinsfile or checkout for repair hints",
            **({"V":"View impact results and select a pipeline"} if results is not None else {}),
            "D":"Open Docker setup on the verified daemon host | choose K there",
            "E":"Export masked console, optional AI report and automation templates",
            "P":"Show preflight, verification and rollback steps",
            "0":"Back without rebuilding"})
        if action=="0":
            return
        try:
            if action=="G":
                if results is None:
                    found = discover_job(job)
                    if found:
                        source, results = found
                        print("Matching local file:", ascii(str(source)))
                        print("Check the failed revision. Suggested public settings:", results[0][1])
                        pick = terminal.ask("Enter uses these suggestions, M for manual entry, B to go back > ").strip().upper()
                        if pick not in ("", "M"):
                            results = None
                            continue
                        hints = results[0][1] if not pick else {}
                print("1. Choose the Linux Docker daemon host, not the SSH deployment destination.")
                print("2. S connects via SSH, K selects a login key, L runs here on Linux.")
                print("3. Verify the daemon. Use an approved saved key, same-host public key or owner fingerprint.")
                print("4. Review before INSTALL and SMOKE. No automatic deployment or rebuild.")
                print("Selected public suggestions:", hints or "none")
                if not terminal.ask("Enter opens host selection, B goes back > ").strip():
                    launch_guide(hints)
            elif action in ("A","V"):
                if action=="A":
                    raw = terminal.ask("Absolute checkout directory OR Jenkinsfile path (Enter cancels) > ").strip().strip('"')
                    if not raw:
                        continue
                    root = Path(raw)
                    if not root.is_absolute() or root.is_symlink():
                        raise ValueError("Use an absolute, unlinked checkout directory or Jenkinsfile path.")
                    results, hints = None, {}
                    results = scan(root.resolve(strict=True))
                hints = review(results, job, number)
            elif action=="D":
                print("Use the actual Linux Docker daemon host, which can differ from the controller.")
                open_setup("docker-setup")
            elif action=="P":
                ui.show_help("Before retrying", """Confirm the exact revision, Docker context and execution node.
Use G to verify an independently approved fingerprint and provision a missing SSH file.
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
                    ui.show_help(file.name,file.read_text("utf8"),path=file)
        except ui.Jump:
            continue
        except FileNotFoundError:
            print("Path not found. Check the spelling and use a path on this machine.")
        except PermissionError:
            print("Access denied. Check source and export folder permissions.")
        except ValueError as error:
            print("Review input:", str(error) if action in ("A", "V") else "Verify the report format, build and private export folder.")
        except OSError as error:
            print("Unable to access the selected path.", type(error).__name__)
