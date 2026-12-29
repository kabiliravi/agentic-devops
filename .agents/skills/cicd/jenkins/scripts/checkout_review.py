# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Match a failed HTTPS or SSH checkout to literal Groovy arguments. Never run build code."""
from dataclasses import dataclass, field
import os
import stat
import tempfile
from pathlib import Path
import re

from terminal import ask

ID = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}"
SOFT_LIMIT = 1048576


def repository(url):
    # Drop userinfo from comparison and output. Do not equate different paths or ports.
    if url.startswith(("git@", "ssh://")):
        from git_access import ssh_url
        from controller import Problem
        try:
            return ssh_url(url).removesuffix(".git")
        except (Problem, ValueError):
            return ""
    match = re.fullmatch(r"https://(?:[^/@\s]+@)?([a-zA-Z0-9.-]+(?::\d{1,5})?)(/[A-Za-z0-9._/-]+)", url)
    if not match or any(p in (".", "..") for p in match[2].split("/")):
        return ""
    return "https://" + match[1].lower() + match[2].rstrip("/").removesuffix(".git")


@dataclass
class Evidence:
    stage: str = ""
    initial_fetch: bool = False
    selected_id: str = ""
    missing: str = ""
    repo: str = ""
    verified: dict = field(default_factory=dict)
    docker: bool = False
    launcher: bool = False
    revisions: dict = field(default_factory=dict)
    failed: bool = False
    ambiguous: bool = False
    failures: int = 0
    requests: set = field(default_factory=set)

    def read(self, text):
        stage = credential = current = missing = ""
        started = False
        loading = False
        for raw in text.splitlines():
            line = raw.strip()
            if line.startswith("Checking out git ") and " to read " in line:
                loading = True
            if line.startswith("[Pipeline]"):
                loading = False
            if line.startswith("[Pipeline] { ("):
                stage = line[14:-1] if line.endswith(")") else ""
            if line in ("[Pipeline] git", "[Pipeline] checkout", "[Pipeline] // stage",
                        "[Pipeline] stage", "[Pipeline] Start of Pipeline"):
                credential = current = missing = ""
            if line == "[Pipeline] // stage":
                stage = ""
            if line.startswith("[Pipeline] parallel"):
                self.ambiguous = True
            if line.startswith("[Pipeline] withDockerContainer"):
                started = True
            if started and line.startswith("$ docker top "):
                self.docker = True
            if "Warning: JENKINS-30600:" in line:
                self.launcher = True
            m = re.fullmatch("using credential (" + ID + ")", line)
            if m:
                credential, missing = m[1], ""
            m = re.fullmatch(r"""Warning: Credentials?Id ["'](""" + ID + r""")["'] could not be found\.""", line, re.I)
            if m:
                missing, credential = m[1], ""
            if line.startswith("> git config remote.origin.url "):
                current = repository(line.split()[4]) if len(line.split()) > 4 else ""
            if line.startswith("> git fetch "):
                current = next((repository(word) for word in line.split() if word.startswith(("https://", "git@", "ssh://"))), "")
            if missing and current and line.startswith(("> git config remote.origin.url ", "> git fetch ")):
                self.requests.add((missing, current))
            m = re.match(r"> git checkout -f ([a-f0-9]{40,64})\b", line)
            if m and current and credential:
                self.verified.setdefault(current, set()).add(credential)
                self.revisions[current] = m[1]
            m = re.search(r"fatal: Authentication failed for ['\"]([^'\"]+)['\"]", line)
            denied = current.startswith("ssh://") and "Permission denied (publickey" in line
            if m or denied:
                self.failures += 1
                self.repo = repository(m[1]) if m else current
                if missing and self.repo:
                    self.requests.add((missing, self.repo))
                self.initial_fetch = loading
                self.selected_id = credential
                self.missing = missing
                self.stage = stage if re.fullmatch(r"[\w .()/:-]{1,100}", stage) else ""
                if current and current != self.repo:
                    self.ambiguous = True
        self.failed = bool(re.search(r"(?m)^Finished: FAILURE\s*$", text))
        if self.failures > 1 or "Finished: SUCCESS" in text:
            self.ambiguous = True

    def replacement(self):
        ids = self.verified.get(self.repo, set())
        if self.failed and self.missing and not self.ambiguous and len(ids) == 1 and self.missing not in ids:
            return next(iter(ids))

    @property
    def protocol(self):
        return "SSH" if self.repo.startswith("ssh://") else "HTTPS"

    def describe(self):
        if not self.failures:
            return
        if self.initial_fetch and self.failed and not self.ambiguous:
            print("Jenkins could not fetch the Jenkinsfile. No Pipeline stages ran.")
            print("Job configuration > Pipeline script from SCM |",self.repo,"| selected ID",self.selected_id or self.missing or "unknown")
            print("Check repository read access and the job SCM credential. Deployment keys are separate.")
            return
        print("SCM |", self.stage or "Check stage", "|", self.protocol, "Git authentication failed.")
        if self.missing:
            print("Credential unavailable to this job:", self.missing, "| Check ID, folder scope and type.")
        if self.docker:
            print("Docker reached container startup. Check Git access before changing Docker.")
        if self.launcher:
            print("JENKINS-30600 is a separate launcher warning. Git may run on the agent.")
        if self.replacement():
            print("Earlier checkout of the same repository used:", self.replacement())
            print("Compare the Jenkinsfile with revision", self.revisions[self.repo], "before editing.")
            print("If branch, directory and revision are identical, review whether the second checkout is needed.")
        else:
            print("No unique credential match. Verify repository access and a job-visible credential of the right type.")
        print("Review skipped stages after checkout succeeds.")


# Mask comments and strings while preserving offsets. Only simple literal arguments are editable.
TOKEN = re.compile(r"""//[^\n]*|/\*.*?\*/|'{3}.*?'{3}|"{3}.*?"{3}|'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*" """.strip(), re.S)
ARG = re.compile(r"""([a-zA-Z]\w*)\s*:\s*(['"])([^'"\r\n\\$]*)\2""")


def matches(text, evidence=None):
    masked = TOKEN.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), text)
    stages = []
    for st in re.finditer(r"\bstage\s*\(", masked):
        literal = re.compile(r"""\s*['"]([^'"\r\n$]+)['"]\s*\)""").match(text, st.end())
        stages.append((st.start(), literal[1] if literal else None))
    index = 0
    current = ""
    for step in re.finditer(r"(?m)(?:^|(?<=[{;]))[ \t]*git\b", masked):
        while index < len(stages) and stages[index][0] < step.start():
            current = stages[index][1]
            index += 1
        if evidence and stages and evidence.stage and current != evidence.stage:
            continue
        pos = step.end()
        args = {}
        parenthesized = re.compile(r"[ \t]*\(").match(text, pos)
        if parenthesized:
            pos = text.index("(", pos) + 1
        while True:
            pos = re.compile(r"\s*").match(text, pos).end()
            match = ARG.match(text, pos)
            if not match or match[1] in args:
                break
            args[match[1]] = match
            pos = match.end()
            sep = re.compile(r"[ \t]*,").match(text, pos)
            if sep:
                pos = sep.end()
                continue
            if parenthesized:
                close = re.compile(r"\s*\)").match(text, pos)
                if not close:
                    break
                pos = close.end()
            if not re.compile(r"[ \t]*(?://[^\n]*)?(?:\r?\n|$|;|})").match(text, pos):
                break
            cred, url = args.get("credentialsId"), args.get("url")
            if cred and url and (evidence is None or (
                    cred[3] == evidence.missing and evidence.repo and repository(url[3]) == evidence.repo)):
                yield cred, url
            break


def preview(report):
    evidence = report.checkout
    evidence.describe()
    if evidence.initial_fetch or not evidence.missing:
        return
    candidates = []
    references = 0
    for name, text, path in report.groovy:
        # Count even indirect occurrences conservatively, e.g. a second GitSCM definition.
        for line_no, line in enumerate(text.splitlines(), 1):
            if evidence.missing in line:
                references += line.count(evidence.missing)
                if references <= 8:
                    print("Credential ID reference:", name, "line", line_no)
        for cred, url in matches(text, evidence):
            print("Source match:", name, "line", text.count("\n", 0, cred.start()) + 1)
            candidates.append((path, text, cred, url))
    new = evidence.replacement()
    if len(candidates) != 1 or references != 1 or not new:
        if report.groovy:
            print("Review git / checkout credentialsId and URL in the failing stage.")
            print("Check shared libraries, variables and multiple matches. No automatic draft.")
        return
    path, text, cred, url = candidates[0]
    print("Proposed change | credentialsId:", evidence.missing, "->", new)
    edits = [(cred.start(3), cred.end(3), new)]
    if url[3].startswith("https://") and "@" in url[3]:
        print("Remove embedded Git login. Keep branch, repository and Docker image unchanged.")
        edits.append((url.start(3), url.end(3), "https://" + url[3].split("@", 1)[1]))
    for start, end, value in sorted(edits, reverse=True):
        text = text[:start] + value + text[end:]
    if path:
        return path, candidates[0][1], text
    print("For a draft, select S and choose the local checkout at the failing revision.")


def apply_local(path, raw, output):
    info = path.stat()
    if (not re.fullmatch(r"(?i)(?:[\w.-]*jenkinsfile(?:\.[\w.-]+)?|[\w.-]+\.groovy)", path.name)
            or info.st_nlink != 1 or not stat.S_ISREG(info.st_mode)
            or (os.name != "nt" and info.st_uid != os.geteuid())):
        print("Apply requires an owned, unlinked Jenkinsfile or Groovy file. Use DRAFT instead.")
        return
    folder = Path(tempfile.mkdtemp(prefix="jenkins-source-backup-"))
    backup = folder/path.name
    with backup.open("xb") as stream:
        stream.write(raw)
    if backup.read_bytes() != raw:
        print("Backup verification failed. No edit.")
        return
    print("Verified original backup:", backup, "| Restore this file to undo the edit.", flush=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as staging:
        tmp = Path(staging)/"updated"
        tmp.write_bytes(output)
        if (tmp.read_bytes() != output or path.resolve() != path or (path.stat().st_ino, path.stat().st_mtime_ns) != (info.st_ino, info.st_mtime_ns)
                or path.read_bytes() != raw):
            print("Source changed or staging failed. No edit.")
            return
        tmp.chmod(stat.S_IMODE(info.st_mode) & 0o777)
        os.replace(tmp, path)
    if path.read_bytes() != output:
        print("Local edit unverified. Inspect the backup before continuing.")
        return
    print("Local fix verified. Review the diff and submit through source control. Jenkins is unchanged.")


def draft(plan):
    path, original, updated = plan
    dest = path.with_name(path.name + ".review")
    print("Local source:", path, "| DRAFT creates", dest)
    print("Confirm revision, repository, stage and credential scope independently of console output.")
    print("APPLY replaces only this file after verifying a private temporary backup.")
    print("Keep copies private. No commit, push or rebuild. No Jenkins settings changed.")
    choice = ask("Type DRAFT for a copy or APPLY for local replacement, Enter cancels > ").strip()
    if choice not in ("DRAFT", "APPLY"):
        return
    try:
        if path.resolve() != path or not path.is_file() or path.stat().st_size > SOFT_LIMIT:
            print("Source unavailable. Scan again.")
            return
        raw = path.read_bytes()
        if raw.decode("utf-8-sig") != original:
            print("Source changed. Scan again.")
            return
        output = updated.encode("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf8")
        if choice == "APPLY":
            apply_local(path, raw, output)
            return
        with os.fdopen(os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600), "wb") as f:
            f.write(output)
        if dest.read_bytes() == output:
            print("Draft verified. Review the diff, submit through source control and rerun the approved job.")
        else:
            print("Draft verification failed. Inspect the copy before retrying.")
    except FileExistsError:
        print("Draft already exists. No overwrite.")
    except (OSError, UnicodeError):
        print("Unable to verify local change. Inspect source, backup and destination before retrying.")
