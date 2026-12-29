# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Follow one Jenkins queue item. All operations after submission are GETs."""
import re
import time
import sys
from urllib.parse import quote, unquote
from controller import ApiError, Problem
import logbook
from session import session

RESULTS = {"SUCCESS", "FAILURE", "ABORTED", "UNSTABLE", "NOT_BUILT"}
BUILD_FIELDS = "number,queueId,building,result"
ROUTE = re.compile(r"(?:job/[A-Za-z0-9_][A-Za-z0-9_.%~-]*/)+")
GUIDANCE = {
    "docker: not found": "Docker CLI missing on the executor. Use O on the actual build host.",
    "permission denied while trying to connect to the docker": "Docker socket denied. Use O then A to test the build account.",
    "no space left on device": "Storage exhausted. Review agent and Docker disk usage before cleanup.",
    "host key verification failed": "Git SSH host verification failed. Verify the fingerprint with the host owner.",
    "authentication failed": "Git authentication failed. Compare the checkout credentials and repository permissions.",
    "couldn't find any revision": "Git revision unavailable. Check branch, refspec and repository.",
    "jenkins-30600": "Launcher warning. Git may run outside the selected container.",
    "maximum checkout retry attempts reached": "Checkout retries exhausted. Fix SCM access before retrying.",
    "skipped due to earlier failure": "Stage skipped due to an earlier failure.",
    "still waiting to schedule": "Waiting for an executor. Check labels, online agents and queue capacity.",
    "no such dsl method": "Unknown Pipeline step. Check shared libraries and installed plugins.",
    "invalid agent type": "Invalid agent type. Review Declarative Pipeline and agent plugins.",
    "failed to compile": "Compilation failed. Review compiler diagnostics in Jenkins.",
}


def route_for(name):
    if not isinstance(name, str) or not name or len(name) > 1024:
        raise Problem("Queue task identity unavailable. Use J with the job and build number.")
    parts = name.split("/")
    if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_. -]*", p) or p.endswith((" ", ".")) for p in parts):
        raise Problem("Unsupported job name. Review the build in Jenkins.")
    return "".join("job/" + quote(p, safe="") + "/" for p in parts)


def job_name(path):
    if not ROUTE.fullmatch(path):
        raise Problem("Unsupported job path for automatic tracking.")
    name = "/".join(unquote(p) for p in path.split("/")[1::2])
    if route_for(name) != path:
        raise Problem("Job path could not be verified.")
    return name


def masked_console(text):
    """Local viewer only. Preserve line numbers while suppressing common secrets."""
    from skill_ai import clean
    private = False
    lines = []
    for raw in text.splitlines():
        line = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw)
        line = "".join(c if c.isprintable() else " " for c in line)
        if private or re.search(r"-----BEGIN .*PRIVATE KEY-----", line):
            private = not re.search(r"-----END .*PRIVATE KEY-----", line)
            line = "[private key omitted]"
        elif re.search(r"(?i)using credential |GIT_ASKPASS|authorization:|cookie:|\bbearer\s+|"
                       r"(?:password|passwd|secret|token|api[_-]?key|access[_-]?key)[\w.-]*['\"]?\s*[:=]|"
                       r"--(?:password|token|secret|api-key)\b", line):
            line = "[sensitive line omitted]"
        elif line.lstrip().startswith(("+ ", "$ ", "> ")):
            line = "[shell command omitted]"
        else:
            line = clean(line)
        lines.append(line)
    return lines


def filtered(text, report):
    from requirements_check import BY_STEP, FAILURES
    lines = []
    evidence = report.checkout
    if evidence.failures:
        lines.append(f"Diagnosis | {evidence.protocol} checkout failed." + (" Credential ID unavailable to the job." if evidence.missing else ""))
        if evidence.initial_fetch and evidence.failed and not evidence.ambiguous:
            lines.append("Diagnosis | Jenkinsfile fetch failed before Pipeline start. Use J to check job SCM access.")
        if evidence.replacement():
            lines.append("Fix | Same repository checked out earlier. Use J then S to review the credential change.")
        if evidence.docker:
            lines.append("Docker reached container startup. Focus on Git authentication.")
    lines.extend("Review | " + note for note in FAILURES if note in report.notes)
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        lower = line.lower()
        stage = re.fullmatch(r"\[Pipeline\] \{ \(([\w .()/:-]{1,90})\)", line)
        step = re.fullmatch(r"\[Pipeline\] (\w+)", line)
        exit_code = re.search(r"script returned exit code ([0-9]{1,5})\b", line)
        exception = re.match(r"(?:Caused by:\s*)?((?:[a-zA-Z0-9_$]+\.){1,12}[\w$]{1,80}(?:Exception|Error)):", line)
        if exception:
            lines.append(f"Exception | {exception[1][:160]} at console line {number}")
        elif lower.startswith(("error:", "fatal:", "caused by:", "panic:", "traceback (")):
            lines.append(f"Error | Inspect console line {number} in F")
        if stage:
            lines.append("Stage | " + stage[1])
        elif step and step[1] in BY_STEP:
            lines.append("Step | " + step[1])
        elif exit_code:
            lines.append("Exit code | " + exit_code[1])
        elif missing := re.fullmatch(r"ERROR: Could not find credentials entry with ID '([A-Za-z0-9_.-]{1,128})'", line):
            lines.append("Missing Jenkins credential ID | " + missing[1] +
                         " | Verify the job folder, binding type and exact ID before retrying.")
        elif line.startswith("using credential "):
            lines.append("SCM | Jenkins credential selected")
        elif line.startswith("Warning: CredentialId ") and "could not be found" in line:
            lines.append("SCM | Credential unavailable")
        else:
            for pattern, message in GUIDANCE.items():
                if pattern in lower:
                    lines.append(message)
                    break
    if len(lines) > 3500:
        lines = lines[:100] + ["... middle omitted ..."] + lines[-3400:]
    return ["Diagnosis | " + hint for hint in vars(report).get("findings", [])] + lines


def initial_https(report):
    ev=report.checkout
    return (ev.initial_fetch and ev.failed and not ev.ambiguous and ev.protocol=="HTTPS"
            and ev.repo.startswith("https://bitbucket.org/") and bool(ev.selected_id or ev.missing))


def review_initial(c,path,report,menu):
    from requirements_check import inspect
    from credential_repair import initial_checkout
    report.remotes=inspect(c,path,build=None).remotes
    return initial_checkout(report,menu,c,path)


def capture(c, path, number, state, report=None, *, announce=True, viewer=None):
    from requirements_check import Report, console
    from checkout_review import preview
    job = job_name(path)
    try:
        code, headers, data = c.request(path + str(number) + "/consoleText")
        if code != 200 or "text/html" in headers.get("Content-Type", "").lower():
            raise Problem(f"HTTP {code}. Check build read permissions and sign-in redirects.")
    except Problem as exc:
        print("Console unavailable |", exc, "Use J to retry reading this build without resubmitting.")
        if report is not None:
            report.notes.add("Console unavailable. Check permissions and response size.")
        return
    text = data.decode("utf-8", "replace")
    findings = report if report is not None else Report()
    if viewer is not None:
        viewer[:] = masked_console(text)
    console(findings, text)
    lines = filtered(text, findings)
    saved = logbook.capture(job, number, state, lines + ["Result | " + state])
    for hint in (dict.fromkeys(lines) if announce else ()):
        if hint.startswith(("Diagnosis | ", "Missing Jenkins credential ID |")):
            print(hint)
    if report is None and state not in ("SUCCESS", "RUNNING"):
        preview(findings)
        for hint in dict.fromkeys(lines):
            if hint.startswith(("Review |", "Exit code |")) or hint in GUIDANCE.values():
                print(hint)
        if initial_https(findings):
            print("Use J for", job, "build", number, "then C to review the job checkout credential.")
            if sys.stdin.isatty() and sys.stdout.isatty():
                from terminal import ask
                from menus import menu
                if ask("G reviews the Jenkinsfile checkout credential, Enter returns > ").strip().upper()=="G":
                    review_initial(c,path,findings,menu)
            return saved
        print("Use J for", job, "build", number, "then W for workspace or S for local source.")
        if (findings.checkout.failures or findings.checkout.requests) and sys.stdin.isatty() and sys.stdout.isatty():
            from terminal import ask
            from menus import menu
            from requirements_check import review
            choice = ask("G checks Git credentials, W scans workspace, S selects local source, Enter returns > ").strip().upper()
            if choice == "G":
                from credential_repair import repair
                repair(c, path, findings, menu)
            if choice in ("W", "S"):
                session.begin(c.url, "J", bool(c.auth))
                session.remember("job", job)
                session.remember("diagnostic_build", str(number))
                review(c, path, menu, standalone=True, build=str(number),
                       local="workspace" if choice == "W" else None, first_scan=choice == "S")
    return saved


def recent(c, path, queue):
    rows = c.read(path, "builds[number,queueId]{0,50}").get("builds", [])
    matches = [row.get("number") for row in rows if isinstance(row, dict) and row.get("queueId") == queue]
    if len(matches) != 1:
        raise Problem("Queue item expired. No unique match in the last 50 builds. Inspect recent builds.")
    return matches[0]


def follow(c, queue, path=None, *, timeout=300, interval=3, completed=None):
    deadline = time.monotonic() + timeout
    number = None
    phase = ""
    delays = 0
    try:
        if path:
            job_name(path)
        while True:
            if number is None:
                try:
                    item = c.read(f"queue/item/{queue}/", "id,cancelled,blocked,stuck,task[fullName],executable[number]")
                except ApiError as error:
                    if error.status != 404 or not path:
                        raise
                    number = recent(c, path, queue)
                    if number is None:
                        raise Problem("Build number unavailable.")
                else:
                    if item.get("id") != queue:
                        raise Problem("Queue ID mismatch or unavailable.")
                    if item.get("cancelled") is True:
                        print("Queue item cancelled. No successful build verified.")
                        logbook.event("QUEUE", "cancelled")
                        return "CANCELLED"
                    name = (item.get("task") or {}).get("fullName")
                    if name:
                        actual = route_for(name)
                        if path and path != actual:
                            raise Problem("Queue job mismatch.")
                        path = actual
                    number = (item.get("executable") or {}).get("number")
                    status = "Blocked or stuck. Check labels and agents." if item.get("blocked") or item.get("stuck") else "Queued"
                    if number is None and phase != status:
                        print(status, "| queue ID", queue, flush=True)
                        phase = status
            if number is not None:
                if not path or type(number) is not int or number < 1:
                    raise Problem("Build job or number unavailable. Use J to inspect the build.")
                try:
                    build = c.read(path + str(number) + "/", BUILD_FIELDS)
                except ApiError as exc:
                    if exc.status != 404 or delays >= 3 or time.monotonic() >= deadline:
                        raise
                    delays += 1
                    time.sleep(interval)
                    continue
                if build.get("number") != number or build.get("queueId") != queue:
                    raise Problem("Build identity mismatch. Automatic tracking stopped.")
                state = build.get("result")
                if build.get("building") is False and state in RESULTS:
                    print("Final result |", job_name(path), f"#{number}", state)
                    logbook.event("BUILD", f"#{number} {state}")
                    if completed is not None:
                        completed(number, state)
                        return state
                    try:
                        capture(c, path, number, state)
                    except (Problem, KeyboardInterrupt, OSError, EOFError):
                        print("Additional diagnostics incomplete. Verified result remains", state)
                    return state
                if build.get("building") is not True and state is not None:
                    raise Problem("Unknown build status.")
                if phase != "Running":
                    print("Running |", job_name(path), f"#{number}", flush=True)
                    phase = "Running"
            if completed is not None:
                elapsed = int(time.monotonic() - (deadline - timeout))
                print(f"Queue {queue} | {phase or 'Waiting'} | {elapsed}s elapsed", flush=True)
            if time.monotonic() >= deadline:
                if number is not None:
                    capture(c, path, number, "RUNNING")
                raise Problem("Tracking timeout. The Jenkins job may still be active.")
            time.sleep(min(interval, max(0, deadline - time.monotonic())))
    except (Problem, KeyboardInterrupt) as error:
        print("Final result unverified |", str(error) or "Tracking interrupted.", "| Q tracks queue ID", queue,
              "without a new build. Do not resubmit blindly.")
        return "UNKNOWN"


def accepted(c, path, code, headers):
    match = re.search(r"(?:^|/)queue/item/([0-9]{1,20})/?$", headers.get("Location", ""))
    if code in (401, 403):
        raise Problem(f"HTTP {code}. Check API token, Job/Build permission and controller security policy.")
    if code == 400:
        raise Problem("HTTP 400. Review required job parameters and use P for a parameterized build.")
    if code not in (201, 202) or not match:
        raise Problem(f"HTTP {code}. No verified queue receipt. Check queue and recent builds before retrying.")
    queue = int(match[1])
    print("Accepted | queue ID", queue, "| Tracking without resubmitting.", flush=True)
    logbook.event("QUEUE", f"accepted ID {queue}")
    name = job_name(path)
    if isinstance(c.url, str) and session.scope is not None:
        session.begin(c.url, "Q", bool(c.auth))
        session.remember("job", name)
        session.remember("number", str(queue))
    return queue


def submitted(c, path, code, headers):
    return follow(c, accepted(c, path, code, headers), path)
