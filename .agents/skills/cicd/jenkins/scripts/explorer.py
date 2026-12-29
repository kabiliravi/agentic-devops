# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Interactive Jenkins resource requests. Never render arbitrary response bodies."""
import hashlib
import json
import os
import re
from terminal import ask as input
import secrets
from pathlib import Path
from urllib.parse import quote, unquote, urlencode

from controller import Problem
from session import session

LIMIT = 4 * 1024 * 1024
METHODS = ("GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE")
FIELDS = {"name", "displayName", "number", "id", "color", "result", "building",
          "duration", "timestamp", "offline", "idle", "buildable", "inQueue",
          "jobs", "items", "builds", "computer", "views", "plugins", "shortName",
          "version", "active", "totalExecutors", "busyExecutors", "quietingDown",
          "lastBuild", "lastSuccessfulBuild", "lastFailedBuild", "executable", "_class"}


def route_for(value):
    if value.startswith("//") or re.search(r"[:?#\\\x00-\x1f\x7f]", value):
        raise Problem("Use a controller-relative path. Enter query fields separately.")
    value = value.removeprefix("/")
    decoded = value
    for _ in range(6):
        if re.search(r"[\x00-\x1f\x7f\\]", decoded) or "//" in decoded or any(
                p.split(";")[0] in (".", "..") for p in decoded.split("/")):
            raise Problem("Ambiguous path or traversal rejected.")
        if unquote(decoded) == decoded:
            return quote(value, safe="/%~!$&'()*+,;=@")
        decoded = unquote(decoded)
    raise Problem("Too many layers of URL escaping.")


def pairs(label):
    fields = []
    print("Public values only. Repeat names for multiple values. Enter finishes.")
    while True:
        name = input(label + " name: ").strip()
        if not name:
            return fields
        if re.search(r"token|secret|password|authorization|cookie|crumb|api[-_]?key", name, re.I):
            raise Problem("Keep credentials out of fields.")
        fields.append((name, input("Value: ")))


def read_file():
    path = Path(input("Reviewed non-secret file path: ").strip().strip('"'))
    if not path.is_file():
        raise Problem("Expected a regular file.")
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise Problem("File exceeds 4 MiB.")
    return path.name, data


def multipart(fields):
    boundary = secrets.token_hex(24)
    data = bytearray()

    def append(name, content, filename=None):
        if not re.fullmatch(r"[A-Za-z0-9_. /-]+", name):
            raise Problem("Invalid multipart field name.")
        header = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"'
        if filename:
            if not re.fullmatch(r"[A-Za-z0-9_. -]+", filename):
                raise Problem("Use a simple upload filename.")
            header += f'; filename="{filename}"\r\nContent-Type: application/octet-stream'
        data.extend(header.encode() + b"\r\n\r\n" + content + b"\r\n")
        if len(data) > LIMIT:
            raise Problem("Combined upload exceeds 4 MiB.")

    for key, value in fields:
        append(key, value.encode())
    while True:
        name = input("File parameter name (blank finishes): ").strip()
        if not name:
            break
        filename, content = read_file()
        append(name, content, filename)
    data.extend(f"--{boundary}--\r\n".encode())
    return bytes(data), "multipart/form-data; boundary=" + boundary


def payload(menu):
    key = menu("Request body", {"1": "Empty", "2": "Form fields", "3": "JSON file",
                               "4": "XML file", "5": "Multipart fields and files",
                               "6": "Other file and media type", "B": "Edit nonsecret JSON", "W": "Edit nonsecret XML", "0": "Cancel"})
    form = "application/x-www-form-urlencoded"
    if key == "0":
        raise Problem("Cancelled.")
    if key == "1":
        return b"", form
    if key == "2":
        return urlencode(pairs("Form field")).encode(), form
    if key == "5":
        return multipart(pairs("Form field"))
    if key in ("B", "W"):
        from text_editor import edit
        text = edit("Jenkins request body | Visible text only. No secrets.", limit=65536)
        if not text:
            raise Problem("Cancelled.")
        if key == "B":
            try:
                json.loads(text)
            except ValueError:
                raise Problem("Invalid JSON. Request cancelled.") from None
        return text.encode("utf8"), "application/json" if key == "B" else "application/xml"
    _, data = read_file()
    if key == "3":
        json.loads(data)
        return data, "application/json"
    if key == "4":
        return data, "application/xml"
    mime = input("Media type (e.g. text/plain): ").strip()
    if not re.fullmatch(r"[\w.+-]+/[\w.+-]+", mime, re.ASCII):
        raise Problem("Invalid media type.")
    return data, mime


def summary(value, depth=0):
    if depth > 5:
        return "..."
    if isinstance(value, dict):
        return {k: summary(v, depth+1) for k, v in value.items() if k in FIELDS}
    if isinstance(value, list):
        return [summary(v, depth+1) for v in value[:20]]
    return value[:120] if isinstance(value, str) else value


def result(code, headers, data):
    print("HTTP", code, "|", len(data), "bytes")
    queue = re.search(r"/queue/item/([0-9]+)/?$", headers.get("Location", ""))
    if queue:
        print("Queue ID", queue[1], "| use Q to track")
    if 300 <= code < 400:
        print("Redirect not followed. Verify the resource before retrying.")
        return
    if not 200 <= code < 300:
        print("Check endpoint, permissions and request format. Inspect state before retrying.")
        return
    if not data:
        return
    print("SHA-256", hashlib.sha256(data).hexdigest())
    if "json" in headers.get("Content-Type", "").lower():
        try:
            obj = json.loads(data)
            if isinstance(obj, (list, dict)):
                print(json.dumps(summary(obj), indent=2, ensure_ascii=True)[:6000])
        except (ValueError, RecursionError):
            print("JSON preview unavailable.")
    print("Raw response hidden. Save only approved non-secret data in a private user profile.")
    if input("Type SAVE for a new private .bin file in your home directory: ") == "SAVE":
        path = Path.home() / ("jenkins-" + secrets.token_hex(8) + ".bin")
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY |
                              getattr(os, "O_BINARY", 0), 0o600), "wb") as stream:
            stream.write(data)
        print("Saved", path)


def shortcut(menu):
    key = menu("Guided requests", {"B": "Start regular build and track result",
                                   "P": "Start build with parameters and track result",
                                   "4": "Build with file parameters", "D": "Review obsolete jobs for deletion",
                                   "1": "Copy a job in the same folder", "2": "Stop a build",
                                   "3": "Cancel queue item",
                                   "5": "Scan multibranch or organization folder",
                                   "6": "Read build test report", "7": "Read Pipeline stages",
                                   "8": "Download artifact", "0": "Back"})
    if key == "0":
        raise Problem("Cancelled.")
    if key=="D":
        return "Cleanup","",""
    if key in ("B","P"):
        from workflow import job_path
        name = session.ask("job", "Full job path (folder/job)")
        path = job_path(name)
        session.remember("job",name)
        return ("Build" if key=="B" else "Parameters"),path,name
    if key == "3":
        item = session.ask("number", "Queue ID")
        if not re.fullmatch("[0-9]+", item):
            raise Problem("Expected a numeric queue ID.")
        session.remember("number", item)
        return "POST", "queue/cancelItem", [("id", item)]
    parts = session.ask("job", "Full job name, e.g. team/demo").split("/")
    if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_. -]*", part) for part in parts):
        raise Problem("Use simple folder and job names or the custom endpoint option.")
    session.remember("job", "/".join(parts))
    parent = "".join("job/" + quote(part) + "/" for part in parts[:-1])
    job = parent + "job/" + quote(parts[-1]) + "/"
    if key == "1":
        name = session.ask("copy", "New job name")
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_. -]*", name):
            raise Problem("Invalid job name.")
        session.remember("copy", name)
        print("Check copied triggers, permissions and credential references before use.")
        return "POST", parent + "createItem", [("name", name), ("mode", "copy"), ("from", parts[-1])]
    if key in ("4", "5"):
        return "POST", job + ("buildWithParameters" if key == "4" else "build"), []
    number = session.ask("number", "Build number")
    if not re.fullmatch("[0-9]+", number):
        raise Problem("Expected a numeric build number.")
    session.remember("number", number)
    build = job + number + "/"
    if key == "8":
        artifact = route_for(input("Relative artifact path: ").strip())
        return "GET", build + "artifact/" + artifact, []
    return ("POST" if key == "2" else "GET"), build + {
        "2": "stop", "6": "testReport/api/json", "7": "wfapi/describe"}[key], []


def verify_guided(c, route, query):
    """Read the affected resource once, never follow an arbitrary Location URL."""
    args = dict(query)
    try:
        if route.endswith("createItem") and args.get("mode") == "copy":
            name = args["name"]
            dest = route[:-len("createItem")] + "job/" + quote(name, safe="") + "/"
            if c.read(dest, "name").get("name") == name:
                print("Destination job exists. Review copied configuration and triggers.")
                return
        elif route == "queue/cancelItem":
            number = args["id"]
            item = c.read("queue/item/" + number + "/", "id,cancelled,executable[number]")
            if item.get("id") == int(number) and item.get("cancelled") is True:
                print("Queue cancellation verified.")
                return
        elif route.endswith("/stop"):
            path, number, _ = route.rsplit("/", 2)
            info = c.read(path + "/" + number + "/", "number,building,result")
            if info.get("number") == int(number) and info.get("building") is False:
                if info.get("result") == "ABORTED":
                    print("Build stopped. ABORTED verified.")
                    return
                print("Build no longer running. Verify its final result in build details.")
                return
    except Problem as error:
        print("Readback unavailable |", error)
    print("Effect unverified or still pending. Inspect the resource before retrying.")


def explore(c, menu):
    print("Controller", c.url)
    print("See each resource's /api/ page for available fields and operations.")
    key = menu("REST API", {"1": "JSON resource", "2": "XML resource", "3": "Python representation",
                             "4": "Custom core or plugin endpoint", "5": "Guided job and build actions", "0": "Back"})
    if key == "0":
        return
    print("Enter only non-secret paths and values. Authentication is automatic.")
    method = "GET"
    custom = key == "4"
    query = []
    if key == "5":
        method, route, query = shortcut(menu)
        if method=="Cleanup":
            from job_admin import administration
            return administration(c,menu,"D")
        if method in ("Build","Parameters"):
            from workflow import change
            return change(c,method,query,route,check=True)
    elif custom:
        method = session.ask("method", "Method GET / HEAD / OPTIONS / POST / PUT / PATCH / DELETE", "GET").upper()
        if method not in METHODS:
            raise Problem("Unsupported method.")
        session.remember("method", method)
        route = route_for(input("Relative endpoint, e.g. job/demo/42/api/json: ").strip())
    else:
        value = session.ask("resource", "Resource, e.g. job/team/job/demo (! for root)")
        resource = route_for(value)
        session.remember("resource", value)
        route = (resource.rstrip("/") + "/" if resource else "") + "api/" + {
            "1": "json", "2": "xml", "3": "python"}[key]
    if key != "5":
        print("Query examples: tree, depth, xpath, wrapper, exclude")
        query = pairs("Query")
    body, mime = None, "application/x-www-form-urlencoded"
    write = method not in ("GET", "HEAD", "OPTIONS")
    if write:
        if not c.auth:
            raise Problem("Use L to authenticate before writes.")
        if c.health() is None:
            raise Problem("Health check failed.")
        if key == "5":
            body = b""
            if route.endswith("/buildWithParameters"):
                body, mime = multipart(pairs("Form field"))
        else:
            body, mime = payload(menu)
        if len(body) > LIMIT:
            raise Problem("Request exceeds 4 MiB.")
    print(method, c.url + "/" + route + ("?" + urlencode(query) if query else ""))
    if write:
        print("Body", mime, len(body), "bytes | SHA-256", hashlib.sha256(body).hexdigest())
    if custom or write:
        print("Check the resource first. Custom actions can deploy, incur costs, interrupt service")
        print("or permanently delete data. Confirm expected effects, approval and tested recovery.")
        phrase = method + " /" + route
        if input(f"Type {phrase} to send once: ", completion=phrase) != phrase:
            print("Cancelled.")
            return
    if write:
        print("Verify the affected resource after this request, even on timeout. Do not replay blindly.")
    response = c.request(route, query, body, mime, method=method, capture=True)
    if method == "POST" and route.endswith(("/build", "/buildWithParameters")):
        from build_monitor import submitted
        return submitted(c, route.rsplit("/", 1)[0] + "/", response[0], response[1])
    result(*response)
    if write and key == "5" and response[0] in (200, 201, 202, 204, 302, 303):
        verify_guided(c, route, query)
    elif write:
        print("Custom request outcome unverified. Read the affected resource before retrying.")
