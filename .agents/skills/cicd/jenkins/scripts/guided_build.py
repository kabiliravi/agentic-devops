# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""One receipt per guided run. Revisiting a step never replays the build."""
from pathlib import Path
import build_monitor as monitor
import terminal
from controller import Problem
from session import session

PAGE = "ABCDEFGHIJ"
STEPS = ("Select job", "Review and submit", "Track queue", "Console log", "Troubleshoot")


def typed():
    default = (session.scope or {}).get("job", "")
    value = terminal.ask(f"Full job name or folder/job [{default}] (! cancels) > ").strip() or default
    if not value or value == "!":
        return
    monitor.route_for(value)
    return value


def browse(c, menu):
    stack = [("", 0)]
    while stack:
        folder, start = stack[-1]
        path = monitor.route_for(folder) if folder else ""
        fields = "jobs[name,_class,buildable,color]" + f"{{{start},{start+len(PAGE)+1}}}"
        jobs = c.read(path, fields).get("jobs")
        if not isinstance(jobs, list):
            raise Problem("Job list unavailable. Check folder visibility and Jenkins Job/Read access.")
        options, entries = {}, {}
        for key, row in zip(PAGE, jobs):
            name = row.get("name") if isinstance(row, dict) else None
            if not isinstance(name, str) or "/" in name:
                continue
            full = folder + "/" + name if folder else name
            try:
                monitor.route_for(full)
            except Problem:
                print("Skipped an unsupported Jenkins item name.")
                continue
            kind = str(row.get("_class", ""))
            group = kind.endswith(("Folder", "MultiBranchProject", "MultiBranchPipeline"))
            label = "[folder]" if group else "[disabled]" if row.get("buildable") is False else "[job]"
            entries[key] = (full, group)
            options[key] = label + " " + name
        if len(jobs) > len(PAGE):
            options["N"] = "Next page"
        if start:
            options["P"] = "Previous page"
        options["T"] = "Type full job name"
        options["0"] = "Parent folder" if folder else "Return"
        key = menu(f"Jobs / {folder or 'root'} / page {start//len(PAGE)+1}", options)
        if key == "0":
            stack.pop()
        elif key in ("N", "P"):
            stack[-1] = folder, start + (len(PAGE) if key == "N" else -len(PAGE))
        elif key == "T":
            name = typed()
            if name:
                return name
        else:
            full, group = entries[key]
            if group:
                stack.append((full, 0))
            else:
                return full


def run(c, menu, change):
    from runtime import ui
    from requirements_check import Report, review
    from skill_ai import help_session

    job = path = ""
    queue = number = saved = None
    state = ""
    step = reached = 0
    findings = Report()

    def finish(build, result):
        nonlocal number, state
        number, state = build, result

    def show():
        nonlocal saved
        if not saved or not saved.is_file():
            saved = monitor.capture(c, path, number, state, findings)
        if saved:
            ui.view_logs(["jenkins"], terminal.key if terminal.LIVE else None,
                         lambda: [("jenkins-build", saved)])
        else:
            print("Log unavailable. Use L to retry this exact build.")

    while True:
        title = f"Build {step+1}/5 | {STEPS[step]} | {job or c.url}"
        if queue is not None:
            title += f" | queue {queue}"
        if number:
            title += f" | #{number} {state}"
        actions = {}
        if step < reached:
            actions["N"] = "Next completed step (no new request)"
        if step == 0 and queue is None:
            actions.update(B="Browse jobs and folders", T="Type full Jenkins job name")
        elif step == 1 and queue is None:
            actions.update(B="Review build | detect parameters", P="Review parameters and defaults",
                           D="Delete selected job | review first, no build")
        elif step == 2 and not number:
            actions["Q"] = "Continue monitoring this queue item"
        elif step >= 3:
            actions["L"] = "View this build's filtered log"
            if step == 3:
                actions["N"] = "Next | Troubleshoot"
            else:
                if monitor.initial_https(findings):
                    actions["G"] = "Repair Jenkinsfile checkout | review job Git credential"
                actions.update(A="AI editor with build diagnostics | Alt+A for modes",
                               J="Diagnose build | W source, B missing deployment bindings")
        if step:
            actions["K"] = "Previous step"
        actions["0"] = "Return to Jenkins"
        try:
            key = menu(title, actions)
            if key == "0":
                return queue is not None and not number and state != "CANCELLED"
            if key == "K":
                step -= 1
            elif key == "N":
                step += 1
                reached = max(reached, step)
            elif step == 0:
                selected = browse(c, menu) if key == "B" else typed()
                if selected:
                    job, path = selected, monitor.route_for(selected)
                    session.remember("job", job)
                    step = reached = 1
            elif key == "D":
                if step == 1 and queue is None:
                    from job_admin import administration
                    print("Review deletion of", job, "on", c.url, "| No build will start.")
                    try:
                        removed = administration(c, menu, "D", path)
                    except (Problem, OSError) as exc:
                        print("Deletion blocked or unverified |", exc, "Check the job list before retrying.")
                        removed = None
                    if removed:
                        session.forget_job(job)
                    if removed is not False:
                        job = path = ""
                        step = reached = 0
                    else:
                        print("Cancelled. No job deleted.")
                continue
            elif step in (1, 2):
                if queue is None:
                    try:
                        queue = change(c, "Parameters" if key == "P" else "Build",
                                       job, path, check=True, receipt_only=True)
                    except Problem as exc:
                        print("Stopped |", exc, "Check queue and history before trying another submission.")
                        return
                    if queue is None:
                        continue
                    step = reached = 2
                status = monitor.follow(c, queue, path, completed=finish)
                if status == "CANCELLED":
                    return False
                if number:
                    step = reached = 3
                    show()
                    step = reached = 4
                    if findings.bindings:
                        review(c, path, menu, standalone=True, build=str(number))
            elif key == "G" and monitor.initial_https(findings):
                monitor.review_initial(c,path,findings,menu)
            elif key == "L":
                show()
            elif key == "A":
                evidence = f"Jenkins build #{number} | {state}"
                if saved:
                    lines = ui.read_log(saved)
                    priority = ("Diagnosis |", "Missing Jenkins credential ID |")
                    summary = [line for line in lines if line.startswith(priority)]
                    other = [line for line in lines[3:] if not line.startswith(priority)]
                    detail = "\n".join(other[:12] + other[max(12, len(other)-60):])
                    evidence += "\n" + "\n".join(summary)[:3200] + "\n" + detail[-2400:]
                help_session("jenkins", Path(__file__).resolve().parents[1], evidence=evidence)
            elif key == "J":
                review(c, path, menu, standalone=True, build=str(number))
        except terminal.Jump as exc:
            if str(exc) != "back":
                raise
        except ui.Jump:
            continue
        except (Problem, OSError) as exc:
            print("Check access and retry the read operation |", exc)
