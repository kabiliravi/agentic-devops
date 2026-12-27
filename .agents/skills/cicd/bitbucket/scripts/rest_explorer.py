# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Bitbucket Cloud REST explorer. Only the API origin receives authentication."""
import http.client
import json
import re
from urllib.parse import quote, urlencode, urlsplit

from bitbucket_cloud import KeyProblem, repository
from runtime import Jump
from skill_vault import Vault

HOST = "api.bitbucket.org"
BASE = "/repositories/{workspace}/{repo_slug}"
QUICK = {
    "I": ("Current account", "/user"),
    "W": ("My workspaces", "/user/workspaces"),
    "R": ("Workspace repositories", "/repositories/{workspace}"),
    "D": ("Repository details", BASE),
    "B": ("Branches", BASE + "/refs/branches"),
    "C": ("Commits", BASE + "/commits"),
    "P": ("Pull requests", BASE + "/pullrequests"),
    "L": ("Pipelines", BASE + "/pipelines/"),
    "K": ("Repository access keys", BASE + "/deploy-keys"),
    "H": ("Webhooks", BASE + "/hooks"),
    "J": ("Projects", "/workspaces/{workspace}/projects"),
}
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
LIMIT = 2 ** 20
# Do not dump arbitrary values, descriptions, tokens, key material or server messages.
VISIBLE = ("type", "uuid", "id", "slug", "full_name", "name", "display_name", "label",
           "title", "state", "result", "build_number", "hash", "is_private", "created_on",
           "updated_on", "status", "size", "page", "pagelen", "target", "ref_name", "workspace", "administrator")


def fetch(host, method, path, auth=None, payload=None):
    headers = {"Accept": "application/json"}
    if auth:
        if host != HOST or not path.startswith("/2.0/"):
            raise KeyProblem("Unexpected API destination.")
        headers["Authorization"] = auth
    if payload is not None:
        headers["Content-Type"] = "application/json"
    conn = http.client.HTTPSConnection(host, timeout=20)
    try:
        conn.request(method, path, payload, headers)
        res = conn.getresponse()
        code = res.status
        if not 200 <= code < 300:
            hint = {400: "Check path, parameters and JSON fields.", 401: "Replace expired or invalid login.",
                    403: "Check token scopes and account permissions.", 404: "Check target and visibility.",
                    409: "Conflict. Inspect current state.", 429: "Rate limited. Wait before retrying."}
            raise KeyProblem(f"HTTP {code} | " + hint.get(code, "Check API documentation. Redirects refused."))
        limit = LIMIT if auth else 16 * LIMIT
        raw = res.read(limit + 1)
        if len(raw) > limit:
            raise KeyProblem("Response too large. Narrow the query.")
        return code, json.loads(raw) if raw.strip() else {}
    except (OSError, ValueError, RecursionError, http.client.HTTPException):
        raise KeyProblem("Connection failed or response was not JSON. Check remote state before retrying.") from None
    finally:
        conn.close()


def operations(spec):
    for path, item in spec["paths"].items():
        if not re.fullmatch(r"/[A-Za-z0-9_./{}~-]+", path) or ".." in path or "//" in path:
            continue
        for method in METHODS:
            op = item.get(method.lower())
            if not op or op.get("deprecated"):
                continue
            types = op.get("x-atlassian-auth-types")
            if types and "api-token" not in types:
                continue
            params = item.get("parameters", []) + op.get("parameters", [])
            yield method, path, op, [p for p in params if p.get("in") == "query"]


def select(ui, catalog):
    groups = sorted({tag for _, _, op, _ in catalog for tag in op.get("tags", [])})
    print("Available groups", ", ".join(ascii(tag) for tag in groups))
    term = ui.ask("Search by group, method, path or summary (* for all, Enter returns)").casefold()
    if not term:
        return
    hits = [row for row in catalog if term == "*" or term in
            " ".join([row[0], row[1], row[2].get("summary", ""), *row[2].get("tags", [])]).casefold()]
    if not hits:
        print("No matching operations.")
        return
    for start in range(0, len(hits), 12):
        page = hits[start:start+12]
        rows = [(chr(65+i), ">", method + " " + path + " " + ascii(op.get("summary", ""))[:100])
                for i, (method, path, op, _) in enumerate(page)]
        if start + len(page) < len(hits):
            rows.append(("N", ">", "Next page"))
        rows.append(("T", ">", "Return to explorer"))
        key = ui.menu(f"REST results {start+1}-{start+len(page)} of {len(hits)}", rows)
        if key != "N":
            if len(key) == 1 and "A" <= key < chr(65+len(page)):
                return page[ord(key)-65]
            return


def build_path(ui, template, defaults, params):
    values = {}
    for field in dict.fromkeys(re.findall(r"{([^{}]+)}", template)):
        value = ui.ask(field, default=defaults.get(field, ""))
        if not value or not value.isprintable() or any(x in ("", ".", "..") for x in value.split("/")):
            raise KeyProblem("Missing or invalid path parameter.")
        values[field] = quote(value, safe="")
    path = "/2.0" + re.sub(r"{([^{}]+)}", lambda m: values[m[1]], template)
    if params:
        print("Query parameters", ", ".join(ascii(p["name"]) for p in params))
    query = ui.ask('Optional query JSON object e.g. {"pagelen": 10} (no secrets, Enter skips)')
    if query:
        fields = json.loads(query)
        if not isinstance(fields, dict) or any(re.search("token|password|secret|authorization|api.key", k, re.I) for k in fields):
            raise KeyProblem("Use a query object without credentials.")
        path += "?" + urlencode(fields, doseq=True)
    return path


def summary(item, token, depth=0):
    if not isinstance(item, dict) or depth > 2:
        return {}
    data = {}
    for field in VISIBLE:
        value = item.get(field)
        if isinstance(value, dict):
            data[field] = summary(value, token, depth+1)
        elif isinstance(value, (str, int, bool)):
            data[field] = str(value).replace(token, "[hidden]")[:120]
    return data


def display(data, token):
    rows = data.get("values", [data]) if isinstance(data, dict) else data
    if isinstance(rows, list):
        for row in rows[:100]:
            print(json.dumps(summary(row, token), ensure_ascii=True))
        print(min(len(rows), 100), "items shown. Sensitive and unrecognized fields omitted.")


def next_page(link, path):
    url = urlsplit(link)
    if (url.scheme, url.netloc, url.path) != ("https", HOST, path.partition("?")[0]) or url.fragment:
        raise KeyProblem("Unexpected pagination destination.")
    return url.path + "?" + url.query


def execute(ui, auth, token, route, defaults, verified):
    method, template, op, params = route
    write = method != "GET"
    print(method, template)
    if template == "/user/workspaces":
        print("Required API token scope | read:workspace:bitbucket")
    for group in op.get("x-atlassian-oauth2-scopes", []):
        print("Scope guidance", ascii(group.get("scopes", [])))
    if write and (ui.data.get("rest_pending") or not verified):
        raise KeyProblem("Run a successful GET first and reconcile any pending write.")
    path = build_path(ui, template, defaults, params)
    body = None
    if write:
        content = op.get("requestBody", {}).get("content", {})
        if content and "application/json" not in content:
            raise KeyProblem("This endpoint needs a non-JSON body. Use the official client.")
        print("Body schema", ascii(content.get("application/json", {}).get("schema", {}))[:400])
        raw = ui.ask("One-line JSON (hidden), /edit for visible nonsecret JSON, blank for none", secret=True)
        if raw == "/edit":
            raw = ui.edit("Bitbucket JSON | Visible text only. No secrets.", limit=65536)
        if raw:
            body = json.dumps(json.loads(raw), allow_nan=False).encode()
            if len(body) > LIMIT:
                raise KeyProblem("Body exceeds 1 MiB.")
    target = path.partition("?")[0]
    print(method, "https://" + HOST + target, "| Query and body omitted from output.")
    if write:
        print("May delete data, change access or trigger paid builds and deployments. Check target, inputs, backup and restore options. Some effects cannot be undone.")
        if ui.ask("Type " + method + " " + target + " to execute") != method + " " + target:
            return False
        ui.remember("rest_pending", method)
        ui.event("api_write_pending")
    for _ in range(50):
        code, data = fetch(HOST, method, path, auth, body)
        print("HTTP", code)
        ui.event("api_write_response" if write else "api_read_ok")
        display(data, token)
        if write:
            print("Response received. Verify the resulting resource with GET, then choose Y to reconcile.")
            if method in ("PUT", "PATCH") and ui.ask("G to inspect this resource with GET now").upper() == "G":
                status, resource = fetch(HOST, "GET", target, auth)
                print("Readback HTTP", status)
                display(resource, token)
                ui.event("api_read_ok")
                return True
            return False
        link = data.get("next") if isinstance(data, dict) else None
        if not link or ui.ask("N next page, Enter finishes").upper() != "N":
            break
        path = next_page(link, path)
    return True


def explore(ui):
    from base64 import b64encode
    previous = ui.api
    ui.api = None
    try:
        print("Bitbucket Cloud | https://api.bitbucket.org/2.0/ | Use a scoped API token.")
        print("Create or revoke at https://id.atlassian.com/manage-profile/security/api-tokens")
        repo = ui.ask("Default workspace/repository or - for account only", default=ui.data.get("repository") or "-")
        defaults = {}
        if repo != "-":
            repo = repository(repo)
            defaults = dict(zip(("workspace", "repo_slug"), repo.split("/")))
            ui.remember("repository", repo)
        vault = Vault("Bitbucket API login", "https://api.bitbucket.org/" + repo, ui.ask)
        email, token = vault.choose() or (ui.ask("Atlassian account email"), ui.ask("Bitbucket API token", secret=True))
        if not re.fullmatch(r"[^:@\s]+@[^:@\s]+", email) or not token or not token.isprintable():
            raise KeyProblem("Enter an email and API token.")
        auth = "Basic " + b64encode((email + ":" + token).encode()).decode()
        catalog, verified, checked = [], False, False
        while True:
            if ui.data.get("rest_pending"):
                print("Unresolved", ui.data["rest_pending"], "| Inspect the target with GET before another write.")
            try:
                actions = [(key, ">", title) for key, (title, _) in QUICK.items()]
                actions += [("M", ">", "Enter a documented REST route manually"),
                            ("S", ">", "Search Atlassian REST catalog / execute an operation"),
                            ("Y", ">", "Reconcile previous write"), ("U", ">", "Switch account or token"),
                            ("T", ">", "Return to skill")]
                key = ui.menu("Bitbucket Cloud REST API", actions)
                if key == "T":
                    return
                if key == "U":
                    return "login"
                if key == "Y":
                    if checked and ui.data.get("rest_pending") and ui.ask("Type REVIEWED after checking the affected resource") == "REVIEWED":
                        ui.remember("rest_pending", "")
                        ui.event("api_reviewed")
                    else:
                        print("Inspect the affected resource first.")
                    continue
                if key == "M":
                    verb = ui.ask("GET, POST, PUT, PATCH or DELETE", default="GET").upper()
                    path = ui.ask("Documented path after /2.0 e.g. /user (no query or secrets)")
                    if (verb not in METHODS or not re.fullmatch(r"/[a-zA-Z0-9_{}./~-]+", path)
                            or "//" in path or ".." in path or "/./" in path):
                        raise KeyProblem("Use a relative API path and a supported method.")
                    route = verb, path, {}, []
                elif key == "S":
                    if not catalog:
                        print("Loading the public OpenAPI catalog from dac-static.atlassian.com without authentication.")
                        catalog = list(operations(fetch("dac-static.atlassian.com", "GET", "/cloud/bitbucket/swagger.v3.json")[1]))
                    route = select(ui, catalog)
                    if not route:
                        continue
                else:
                    route = "GET", QUICK[key][1], {}, []
                if route[0] != "GET" and not ui.data.get("rest_pending"):
                    checked = False
                if execute(ui, auth, token, route, defaults, verified):
                    checked = verified = True
                    vault.verified(email, token)
            except Jump:
                return
            except KeyProblem as exc:
                print("Stopped |", exc)
            except (ValueError, TypeError, KeyError, RecursionError, AttributeError):
                print("Check JSON input and catalog format. Inspect pending changes before retrying.")
    finally:
        ui.api = previous


def launch(ui):
    try:
        while explore(ui) == "login":
            pass
    except (Jump, KeyProblem, OSError, ValueError) as exc:
        print(str(exc) if isinstance(exc, KeyProblem) else "API session closed.")
