# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import hashlib
import os
import re
from terminal import ask as input
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from controller import ApiError, Controller, Problem
from install import install
from explorer import explore
from scm import scm_pipeline
from git_access import guide
from session import session
import terminal as ui
import logbook
import build_monitor
from requirements_check import review, offline
from runtime import open_setup
from menus import ExitCLI, letters, menu

FANCY = sys.stdout.isatty() and not os.getenv("JENKINS_PLAIN") and sys.stdout.encoding.lower() == "utf-8"


def secure_address(client, *, level="login", repair=False):
    print("WARNING | HTTP is unencrypted. Anyone on the network path can read or change")
    print("requests and steal your API token. Prefer HTTPS or SSH. Use a temporary scoped token.")
    while True:
        choices = {"A": "Use unencrypted HTTP this session (asks for confirmation)",
                                "T": "How to generate a Jenkins API token",
                                "1": "Use the Jenkins HTTPS URL",
                                "2": "Connect through an SSH tunnel",
                                "3": "Enter a different URL", "0": "Back"}
        if repair:
            choices = {"A":choices["A"], "2":"SSH to the machine running Jenkins | temporary tunnel", "1":"Use an existing HTTPS endpoint", "0":"Cancel repair"}
        key = menu(client.url, choices, level=level)
        if key == "0":
            return None
        if key == "T":
            client.token_guide()
            continue
        if key == "A":
            if input(f"Accept the risk of exposing your API token, job configuration and any uploaded secrets over HTTP to {client.url}? [y/N] > ").strip().lower() not in ("y","yes"):
                print("HTTP declined. Choose HTTPS, SSH or Back.")
                continue
            client.http_opt_in = True
            return client.url
        if key == "3":
            return ""
        if key == "1":
            url = input("Full trusted HTTPS URL (blank goes back): ").strip()
            if url.lower().startswith("https://"):
                return url
            if repair:
                if url:
                    print("This requires an HTTPS endpoint. Choose A for HTTP or S to open a tunnel.")
                    continue
                return None
            if url:
                print("Expected https:// here. Choose A for the original HTTP URL.")
            continue
        if repair:
            return "SSH"
        print("Only use this if SSH reaches the Jenkins machine and Jenkins listens on its loopback.")
        print("In another terminal replace USER with your SSH login. Verify the SSH host key.")
        print("Keep the command running. If forwarding fails, do not continue.")
        port = client.parts.port or 80
        print(f"ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18080:127.0.0.1:{port} USER@{client.parts.hostname}")
        local = "http://127.0.0.1:18080" + client.parts.path
        if input(f"Tunnel verified and running? Check {local} [y/N] ").lower() == "y":
            return local


def connect(raw="", require_login=False):
    while True:
        raw = raw or input("Full Jenkins URL including context path (blank goes back): ").strip()
        if not raw:
            return
        try:
            client = Controller(raw)
            print("Checking Jenkins API ...")
            state = client.health()
            if session.last.get("url") != client.url:
                session.begin(client.url, "connect", state is None or require_login)
            if state is None or require_login:
                if state is None:
                    print("Server responded with HTTP 401 or 403. Jenkins identity still needs verification.")
                else:
                    print("Sign in again to resume the authenticated session.")
                if not client.allows_token:
                    raw = secure_address(client)
                    if raw is None:
                        return
                    if not client.http_opt_in:
                        continue
                try:
                    state = client.login()
                except Problem as error:
                    print("Login failed |", error)
                    choice = menu(client.url, {"1": "Retry login", "2": "Change URL", "0": "Back"}, level="login")
                    if choice == "0":
                        return
                    if choice == "2":
                        raw = ""
                    continue
            print("OK | Jenkins API reachable", "| draining" if state.get("quietingDown") else "")
            return client
        except Problem as e:
            print("Check failed |", e, "Re-enter the full URL.")
            raw = ""


def job_path(name):
    parts = name.split("/")
    if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_. -]*", p) or p.endswith((" ", "."))
           for p in parts):
        raise Problem("Use simple folder/job names separated by / with no empty segments.")
    return "".join("job/" + quote(p, safe="") + "/" for p in parts)


def pipeline(c, folder):
    print("Paste a GitHub, GitLab or Bitbucket file link, an HTTPS or git@ SSH clone URL, or a local path.")
    print("Do not include credentials in URLs. Private repository access is configured separately.")
    value = session.ask("source", "Jenkinsfile URL or local path").strip('"')
    if "://" in value or value.startswith("git@"):
        return scm_pipeline(c, folder, value, menu)
    source = Path(value)
    with source.open("rb") as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576 or not raw.strip():
        raise Problem("Provide a nonempty Jenkinsfile up to 1 MiB.")
    script = raw.decode("utf-8-sig")
    session.remember("source", str(source.resolve()))
    root = ET.Element("flow-definition", plugin="workflow-job")
    ET.SubElement(root, "actions")
    ET.SubElement(root, "description").text = "Managed from a reviewed Jenkinsfile"
    ET.SubElement(root, "keepDependencies").text = "false"
    ET.SubElement(root, "properties")
    definition = ET.SubElement(root, "definition", {
        "class": "org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition", "plugin": "workflow-cps"})
    ET.SubElement(definition, "script").text = script
    ET.SubElement(definition, "sandbox").text = "true"
    ET.SubElement(root, "triggers")
    ET.SubElement(root, "disabled").text = "true"
    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    ET.fromstring(data)
    print("Jenkinsfile SHA-256", hashlib.sha256(raw).hexdigest())
    return data


def display(rows, fields):
    if not isinstance(rows, list):
        raise Problem("Expected inventory unavailable. Check permissions and API support.")
    print(" | ".join(fields))
    for row in rows:
        print(" | ".join(ascii(row.get(k, "-"))[:160] for k in fields))
    print(len(rows), "shown")


def inventory(c, key):
    route, group, fields = {
        "1": ("", "jobs", "name,color,_class"),
        "2": ("queue/", "items", "id,blocked,stuck,buildable"),
        "3": ("computer/", "computer", "displayName,offline,idle,numExecutors"),
        "4": ("pluginManager/", "plugins", "shortName,version,active"),
        "5": ("", "views", "name,_class"),
    }[key]
    if key == "1":
        folder = session.ask("folder", "Folder path (! for root)")
        route = job_path(folder) if folder else ""
        session.remember("folder", folder)
    display(c.read(route, f"{group}[{fields}]").get(group), fields.split(","))


def parameters():
    values = {}
    print("Only public string/choice values. Never enter secrets.")
    while True:
        name = input("Parameter name (blank finishes): ").strip()
        if not name:
            break
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name) or name in values:
            raise Problem("Invalid or repeated parameter.")
        values[name] = input("Public value: ")
    if not values:
        raise Problem("No parameters supplied.")
    print("Parameters", ascii(values))
    return urlencode(values).encode()


def create_target(c, name):
    while True:
        parent, _, leaf = name.rpartition("/")
        folder = job_path(parent) if parent else ""
        print("Checking Jenkins folder", parent or "(root)", "| job", leaf)
        if leaf.lower().endswith(".jenkinsfile"):
            print("Tip | The Jenkinsfile URL comes next. The suffix is optional in a job name.")
        try:
            item = c.read(folder, "jobs[name]")
        except ApiError as error:
            if not parent or error.status not in (403, 404):
                raise
            print(f"HTTP {error.status} | GET /{folder}api/json | No changes made.")
            print("Folder unavailable. Check spelling, capitalization and Job/Read permission.")
            ancestor = parent.rpartition("/")[0]
            try:
                listing = c.read(job_path(ancestor) if ancestor else "", "jobs[name,_class]")
                visible = [j["name"] for j in listing.get("jobs", [])
                           if j.get("_class", "").endswith(".Folder")]
                print("Visible folders under", ancestor or "(root)", "|",
                      ", ".join(ascii(f)[:80] for f in visible[:6]) or "none listed")
            except Problem:
                print("Could not list the parent. Check visibility with your Jenkins administrator.")
            print("If missing, use Jenkins > New Item > Folder, then retry with the same path.")
        else:
            jobs = item.get("jobs")
            if isinstance(jobs, list) and not item.get("_class", "").endswith(
                    ("MultiBranchProject", "OrganizationFolder")):
                if any(j["name"].casefold() == leaf.casefold() for j in jobs):
                    raise Problem("Job already exists. No overwrite. Choose a different job name.")
                session.remember("job", name)
                return name, folder, leaf
            print("This item is not a regular Jenkins folder. Choose a writable folder.")
        print("Enter a corrected path or just a job name for root (wider credential scope).")
        name = input("Retry folder/job (blank cancels): ").strip()
        if not name:
            return None
        job_path(name)


def change(c, action, name, path, check=False, *, receipt_only=False):
    if not c.auth:
        raise Problem("Choose L to authenticate before changes.")
    if c.health().get("quietingDown"):
        raise Problem("Controller is draining. Wait for normal operation.")
    query, body, mime = None, b"", "application/x-www-form-urlencoded"
    if action == "Create":
        target = create_target(c, name)
        if target is None:
            return
        name, folder, leaf = target
        path = job_path(name)
        route, query = folder + "createItem", {"name": leaf}
        body, mime = pipeline(c, folder), "application/xml"
        impact = "New disabled Pipeline. Uses storage. Removal loses job history."
    else:
        state = c.read(path, "name,buildable,color,inQueue")
        display([state], ["name", "buildable", "color", "inQueue"])
        if state.get("name") != name.split("/")[-1]:
            raise Problem("Job identity mismatch.")
        route = path + action.lower()
        if action in ("Build", "Parameters"):
            if state.get("buildable") is not True:
                raise Problem("Job is not buildable.")
            if action == "Parameters":
                route, body = path + "buildWithParameters", parameters()
            impact = "May deploy, spend agent minutes and incur cloud charges. External effects may persist."
        else:
            impact = "Changes scheduling. Enabling may trigger paid builds. Reversing cannot undo executions."
    if check and action in ("Create", "Enable"):
        if not review(c, path, menu, xml=body if action == "Create" else None):
            return
    print(action, name, "on", c.url, "\n", impact)
    phrase = action.upper() + " " + name
    if action in ("Build", "Parameters"):
        print("NEW BUILD | Not submitted yet. Verify environment, costs and recovery.")
        if state.get("inQueue"):
            print("Already queued. Check U or Q before requesting another build.")
        if state.get("color") == "red":
            print("The previous build failed. A new run may fail again if the cause is unchanged.")
        print("Type exactly:", phrase)
        if check:
            print("Optional: type J to inspect previous results before submitting.")
        answer = input("Confirm new build (Enter cancels) > ", completion=phrase)
        if check and answer.strip().upper() == "J":
            print("HISTORY ONLY | No new build submitted. Choose C to return to confirmation.")
            if not review(c, path, menu):
                print("Cancelled. No new build submitted.")
                return
            print("New build on", c.url, "| Type exactly:", phrase)
            answer = input("Confirm new build (Enter cancels) > ", completion=phrase)
        if answer != phrase:
            print("Cancelled. No new build submitted.")
            return
    elif input(f"Confirm scope, environment, cost and tested recovery. Type {phrase}: ", completion=phrase) != phrase:
        print("Cancelled.")
        return
    logbook.event("CHANGE", action + " approved")
    print("Submitting once. If interrupted, inspect state before retrying.")
    try:
        code, headers, _ = c.request(route, query, body, mime)
    except Problem as error:
        raise Problem(f"{action} outcome unknown for {name}. Inspect before retrying. {error}") from None
    if action in ("Build", "Parameters"):
        if receipt_only:
            return build_monitor.accepted(c, path, code, headers)
        return build_monitor.submitted(c, path, code, headers)
    if code not in (200, 201, 302, 303):
        raise Problem(f"HTTP {code}. Change unverified.")
    try:
        after = c.read(path, "name,color,buildable,_class")
    except Problem as error:
        raise Problem(f"Submitted {action} for {name}. Verification failed: {error} Inspect before retrying.") from None
    disabled = after.get("color") in ("disabled", "disabled_anime")
    if (after.get("name") != name.split("/")[-1] or
            (action == "Create" and not after.get("_class", "").endswith(".WorkflowJob")) or
            (action == "Enable" and after.get("buildable") is not True) or
            (action != "Enable" and not disabled)):
        raise Problem("Expected job state not verified.")
    logbook.event("CHANGE", action + " verified")
    print("Verified |", name, "disabled" if disabled else "enabled")


def number():
    value = session.ask("number", "Numeric ID")
    if not re.fullmatch("[0-9]+", value):
        raise Problem("Expected a numeric ID.")
    session.remember("number", value)
    return value


def operate(c, pending=""):
    choices = {"R": "Guided build | browse jobs, track, view logs and troubleshoot",
               "O": "Docker setup on Jenkins host / agent",
               "M": "Java setup on Jenkins host / agent", "S": "Python setup on Jenkins host / agent", "J": "Diagnose build, manage Pipeline credentials and check plugins",
               "G": "Git credentials, cleanup and Bitbucket SSH setup", "V": "Toggle concise HTTP trace", "T": "API token instructions", "H": "Health", "L": "Login with API token", "1": "Jobs / folders",
               "2": "Queue", "Q": "Follow queue ID to final result and log", "3": "Agents", "4": "Plugins", "5": "Views",
               "6": "Recent builds", "7": "Build details, console log and artifacts",
               "C": "Create disabled Pipeline from Git URL or local file", "E": "Enable job", "D": "Disable job",
               "A": "REST API explorer", "B": "Start new build", "P": "Start new build with parameters", "0": "Disconnect and return to main menu"}
    compact = False
    stepping_back = False
    while True:
        try:
            if not pending:
                ui.reset()
            resuming = bool(pending) and not stepping_back
            stepping_back = False
            if pending:
                key, pending = pending, ""
                print("Resuming", choices[key])
            elif compact and not ui.LIVE:
                answer = input("Choose > (? menu, @ AI help, Z logs, Esc disconnect, X exit) ", single=True).strip().upper() or "0"
                if answer == "X":
                    raise ExitCLI
                if answer == "@":
                    from skill_ai import help_session
                    help_session("jenkins")
                    continue
                if answer == "Z":
                    logbook.view()
                    continue
                key = next((k for k, letter in letters("", choices).items() if letter == answer), answer)
                if key not in choices:
                    compact = False
                    continue
            else:
                key = menu(c.url + (" | UNENCRYPTED" if c.http_opt_in else "") +
                           (" | authenticated" if c.auth else " | anonymous"), choices, level="controller")
        except ui.Jump as nav:
            if str(nav) in ("home", "back"):
                return
            pending = "A" if str(nav) == "api" else ""
            compact = False
            continue
        compact = c.verbose or key in ("C", "V")
        try:
            if key == "0":
                return
            if key in ("O", "M", "S"):
                open_setup({"O": "docker-setup", "M": "java", "S": "python"}[key], c.parts.hostname)
                compact = False
                continue
            logbook.event("ACTION", choices[key])
            if key == "L":
                session.begin(c.url, "connect", True)
            else:
                session.begin(c.url, key, c.auth, resuming)
            if key == "R":
                from guided_build import run
                tracking = run(c, menu, change)
                if not tracking:
                    session.stage("menu")
                continue
            if key == "G":
                guide(menu, c)
                session.stage("menu")
                continue
            if key == "V":
                c.verbose = not c.verbose
                print("HTTP trace", "on" if c.verbose else "off")
                continue
            if key == "T":
                c.token_guide()
                continue
            if key in ("H", "L"):
                if key == "L" and not c.allows_token:
                    address = secure_address(c, level="connected")
                    if not c.http_opt_in:
                        if address is not None:
                            replacement = connect(address)
                            if replacement:
                                c = replacement
                                session.begin(c.url, "connect", c.auth)
                                session.stage("menu")
                        continue
                state = c.login() if key == "L" else c.health()
                if state is None:
                    raise Problem("Login required.")
                print("API reachable | quietingDown =", state.get("quietingDown", "unknown"))
            elif key == "A":
                explore(c, menu)
            elif key in "12345":
                inventory(c, key)
            elif key == "Q":
                saved = dict(session.scope or {})
                queue = number()
                path = job_path(saved["job"]) if saved.get("job") and saved.get("number") == queue else None
                if not path and session.scope:
                    session.remember("job", "")
                    session.remember("number", queue)
                build_monitor.follow(c, int(queue), path)
            else:
                prompt = "New Jenkins job name (or folder/job): " if key == "C" else "Full job path (folder/job): "
                name = session.ask("job", prompt.rstrip(": "))
                path = job_path(name)
                session.remember("job", name)
                fields = "number,building,result,duration,timestamp"
                if key == "J":
                    build = session.ask("diagnostic_build", "Build number or lastBuild", "lastBuild")
                    if build != "lastBuild" and not re.fullmatch("[0-9]+", build):
                        raise Problem("Use a numeric build ID or lastBuild.")
                    session.remember("diagnostic_build", build)
                    review(c, path, menu, standalone=True, build=build)
                elif key == "6":
                    display(c.read(path, f"builds[{fields}]{{0,10}}").get("builds"), fields.split(","))
                elif key == "7":
                    requested = int(number())
                    item = c.read(path + str(requested) + "/", fields + ",artifacts[fileName]")
                    if item.get("number") != requested:
                        raise Problem("Build number mismatch.")
                    state = "RUNNING" if item.get("building") else item.get("result")
                    if state in build_monitor.RESULTS or state == "RUNNING":
                        build_monitor.capture(c, path, requested, state)
                    display([item], fields.split(","))
                    display(item.get("artifacts", []), ["fileName"])
                else:
                    action = dict(C="Create", E="Enable", D="Disable", B="Build", P="Parameters")[key]
                    change(c, action, name, path, check=True)
            logbook.event("ACTION", "finished " + choices[key])
            session.stage("menu")
        except ui.Jump as nav:
            action = str(nav)
            if action == "home":
                return
            if action == "back" and ui.back():
                session.restore = {}
                stepping_back = True
                pending = key
            else:
                ui.reset()
                pending = "A" if action == "api" else ""
            compact = False
        except Problem as e:
            logbook.event("ERROR", "action failed " + key)
            compact = True
            print("Attention |", e)
            if key in "EDBP":
                print("Inspect job and queue before retrying.")
        except (ValueError, OSError, ET.ParseError, KeyError, TypeError, AttributeError):
            print("Invalid file, input or response. Inspect state before retrying.")


def main():
    session.start()
    while True:
        try:
            return home()
        except ExitCLI:
            return
        except ui.Jump as nav:
            if str(nav) in ("jobs", "api"):
                print("Connect to Jenkins first.")
            ui.reset()


def home():
    while True:
        ui.reset()
        last = session.last
        choices = {"B": "Bitbucket SSH key setup on Jenkins host", "1": "Yes, on a machine", "2": "Yes, managed Jenkins / PaaS",
                   "A": "Analyze saved build log and Jenkinsfile offline",
                   "3": "No, install locally or restart a local WAR", "D": "Docker setup via SSH or locally",
                   "J": "Java setup via SSH or locally", "Y": "Python setup via SSH or locally", "0": "Exit"}
        if last:
            if last["stage"] == "submitted":
                print("An operation may have been submitted. Inspect its outcome before retrying.")
            previous = last["action"]
            if previous.isdigit():
                previous = letters("", {"J": "", "B": "", previous: ""})[previous]
            choices = {"R": f"Resume {last['url']} | last action {previous} ({last['stage']})",
                       **choices, "F": "Forget saved defaults and resume point"}
        key = menu("JENKINS  /  Is Jenkins already installed?", choices, level="home")
        if key == "0":
            return
        if key == "B":
            from bitbucket_link import link
            try:
                link()
            except Problem as exc:
                print("Bitbucket setup stopped |", exc)
            continue
        if key == "A":
            offline()
            continue
        if key in ("D", "J", "Y"):
            host = urlsplit(last["url"]).hostname if last else None
            open_setup({"D": "docker-setup", "J": "java", "Y": "python"}[key], host)
            continue
        if key == "F":
            if input("Type FORGET to clear local history: ") == "FORGET":
                session.clear()
            continue
        resume = key == "R"
        if key == "3" or (resume and last["action"] == "install"):
            try:
                session.begin("local", "install", resume=resume)
                install()
                session.stage("menu")
            except Problem as e:
                print("Setup stopped |", e)
            except (ValueError, OSError):
                print("Check Java, filesystem permissions, port and installation media.")
        else:
            default = last.get("url", "")
            if default == "local":
                default = ""
            raw = default if resume else ""
            if default and not resume:
                raw = input(f"Full Jenkins URL [{default}] (! goes back): ").strip() or default
                if raw == "!":
                    continue
            client = connect(raw, resume and last["login"])
            if client:
                same = resume and client.url == default
                pending = last["action"] if same and last["stage"] == "draft" else ""
                if not same or pending == "connect":
                    session.begin(client.url, "connect", client.auth)
                    session.stage("menu")
                    pending = ""
                operate(client, pending)


if __name__ == "__main__":
    try:
        logbook.start()
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nSession ended. Verify pending actions before retrying.")
