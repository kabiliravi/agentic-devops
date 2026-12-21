# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from controller import Controller, Problem
from install import install

FANCY = sys.stdout.isatty() and not os.getenv("JENKINS_PLAIN") and sys.stdout.encoding.lower() == "utf-8"


def menu(title, choices):
    print(f"\n\033[1;36m{title}\033[0m" if FANCY and "NO_COLOR" not in os.environ else "\n" + title)
    for key, label in choices.items():
        print("  ◆" if FANCY else "  >", f"[{key}] {label}")
    while True:
        key = input("Choose > ").strip().upper() or "0"
        if key in choices:
            return key
        print("Choose a displayed key.")


def connect():
    while True:
        raw = input("Full Jenkins URL including context path (blank goes back): ").strip()
        if not raw:
            return
        try:
            client = Controller(raw)
            print("Checking Jenkins API ...")
            state = client.health()
            if state is None:
                print("Access restricted. Verify this is your controller before login.")
                state = client.login()
            print("OK | Jenkins API reachable", "| draining" if state.get("quietingDown") else "")
            return client
        except Problem as e:
            print("Check failed |", e, "Re-enter the full URL.")


def job_path(name):
    parts = name.split("/")
    if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_. -]*", p) or p.endswith((" ", "."))
           for p in parts):
        raise Problem("Use simple folder/job names separated by / with no empty segments.")
    return "".join("job/" + quote(p, safe="") + "/" for p in parts)


def pipeline():
    source = Path(input("Reviewed UTF-8 Jenkinsfile path: ").strip().strip('"'))
    with source.open("rb") as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576 or not raw.strip():
        raise Problem("Provide a nonempty Jenkinsfile up to 1 MiB.")
    script = raw.decode("utf-8-sig")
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
        folder = input("Folder path (blank for root): ").strip()
        route = job_path(folder) if folder else ""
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


def change(c, action, name, path):
    if not c.auth:
        raise Problem("Choose L to authenticate before changes.")
    if c.health().get("quietingDown"):
        raise Problem("Controller is draining. Wait for normal operation.")
    query, body, mime = None, b"", "application/x-www-form-urlencoded"
    if action == "Create":
        parent, _, leaf = name.rpartition("/")
        folder = job_path(parent) if parent else ""
        jobs = c.read(folder, "jobs[name]").get("jobs")
        if not isinstance(jobs, list) or any(j["name"].casefold() == leaf.casefold() for j in jobs):
            raise Problem("Folder unavailable or job exists. No overwrite.")
        route, query = folder + "createItem", {"name": leaf}
        body, mime = pipeline(), "application/xml"
        impact = "New disabled sandboxed Pipeline. Uses storage. Removal loses job history."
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
    print(action, name, "on", c.url, "\n", impact)
    phrase = action.upper() + " " + name
    if input(f"Confirm scope, environment, cost and tested recovery. Type {phrase}: ") != phrase:
        print("Cancelled.")
        return
    print("Submitting once. If interrupted, inspect state before retrying.")
    code, headers, _ = c.request(route, query, body, mime)
    if action in ("Build", "Parameters"):
        location = urlsplit(headers.get("Location", "")).path
        match = re.search(r"/queue/item/(\d+)/?$", location)
        if code != 201 or not match:
            raise Problem(f"HTTP {code}. Queue submission unverified.")
        print("Accepted | queue ID", match[1], "| use Q to check progress. Build success pending.")
        return
    if code not in (200, 201, 302, 303):
        raise Problem(f"HTTP {code}. Change unverified.")
    after = c.read(path, "name,color,buildable,_class")
    disabled = after.get("color") in ("disabled", "disabled_anime")
    if (after.get("name") != name.split("/")[-1] or
            (action == "Create" and not after.get("_class", "").endswith(".WorkflowJob")) or
            (action == "Enable" and after.get("buildable") is not True) or
            (action != "Enable" and not disabled)):
        raise Problem("Expected job state not verified.")
    print("Verified |", name, "disabled" if disabled else "enabled")


def number():
    value = input("Numeric ID: ").strip()
    if not re.fullmatch("[0-9]+", value):
        raise Problem("Expected a numeric ID.")
    return value


def operate(c):
    choices = {"H": "Health", "L": "Login with API token", "1": "Jobs / folders",
               "2": "Queue", "Q": "Track queue ID", "3": "Agents", "4": "Plugins", "5": "Views",
               "6": "Recent builds", "7": "Build details and artifact names",
               "C": "Create disabled Pipeline", "E": "Enable job", "D": "Disable job",
               "B": "Build", "P": "Build with parameters", "0": "Disconnect"}
    while True:
        key = menu(c.url + (" | authenticated" if c.auth else " | anonymous"), choices)
        try:
            if key == "0":
                return
            if key in ("H", "L"):
                state = c.login() if key == "L" else c.health()
                if state is None:
                    raise Problem("Login required.")
                print("API reachable | quietingDown =", state.get("quietingDown", "unknown"))
            elif key in "12345":
                inventory(c, key)
            elif key == "Q":
                item = c.read("queue/item/" + number() + "/", "id,cancelled,executable[number]")
                display([item], ["id", "cancelled", "executable"])
            else:
                name = input("Full job path (folder/job): ").strip()
                path = job_path(name)
                fields = "number,building,result,duration,timestamp"
                if key == "6":
                    display(c.read(path, f"builds[{fields}]{{0,10}}").get("builds"), fields.split(","))
                elif key == "7":
                    item = c.read(path + number() + "/", fields + ",artifacts[fileName]")
                    display([item], fields.split(","))
                    display(item.get("artifacts", []), ["fileName"])
                else:
                    action = dict(C="Create", E="Enable", D="Disable", B="Build", P="Parameters")[key]
                    change(c, action, name, path)
        except Problem as e:
            print("Attention |", e)
            if key in "CEDBP":
                print("Inspect job and queue before retrying.")
        except (ValueError, OSError, ET.ParseError, KeyError, TypeError, AttributeError):
            print("Invalid file, input or response. Inspect state before retrying.")


def main():
    while True:
        key = menu("JENKINS  /  Is Jenkins already installed?", {
            "1": "Yes, on a machine", "2": "Yes, managed Jenkins / PaaS",
            "3": "No, install locally or restart a local WAR", "0": "Exit"})
        if key == "0":
            return
        if key == "3":
            try:
                install()
            except Problem as e:
                print("Setup stopped |", e)
            except (ValueError, OSError):
                print("Check Java, filesystem permissions, port and installation media.")
        else:
            client = connect()
            if client:
                operate(client)


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nSession ended. Verify pending actions before retrying.")
