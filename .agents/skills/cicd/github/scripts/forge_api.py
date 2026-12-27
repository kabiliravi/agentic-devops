# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Read-only provider browsers. Tokens never cross provider boundaries."""
import http.client
import json
import re
from urllib.parse import quote

from operations import Problem, require
from skill_vault import Vault


def fetch(gitlab, token, path):
    host = "gitlab.com" if gitlab else "api.github.com"
    headers = {"User-Agent": "skill-cli", "Accept": "application/json"}
    headers.update({"PRIVATE-TOKEN": token} if gitlab else {"Authorization": "Bearer " + token})
    conn = http.client.HTTPSConnection(host, timeout=20)
    try:
        conn.request("GET", ("/api/v4" if gitlab else "") + path, headers=headers)
        response = conn.getresponse()
        require(response.status == 200, f"HTTP {response.status}. Verify login, token scope, project visibility and rate limit.")
        raw = response.read(2097153)
        require(len(raw) <= 2097152, "Response too large. Choose a smaller resource.")
        return json.loads(raw)
    except (http.client.HTTPException, OSError, ValueError, RecursionError):
        raise Problem("Cannot read API response. Check network and service status.") from None
    finally:
        conn.close()


def browse(ui, gitlab=False):
    provider = "GitLab.com" if gitlab else "GitHub.com"
    origin = "https://gitlab.com/api/v4" if gitlab else "https://api.github.com"
    print(provider, origin, "| Read only. Use a personal token with minimum read access.")
    vault = Vault(provider + " API", origin, ui.ask)
    saved = vault.choose()
    token = saved[1] if saved else ui.ask(provider + " token (hidden)", secret=True)
    if not token:
        return
    require(token.isascii() and token.isprintable() and not any(ch.isspace() for ch in token), "Invalid token format.")
    user = fetch(gitlab, token, "/user")
    login = user.get("username" if gitlab else "login") if isinstance(user, dict) else None
    require(isinstance(login, str) and login, "Unable to verify the account.")
    print("Authenticated as", ascii(login))
    vault.verified(login, token)
    routes = {"B": ("Branches", "repository/branches" if gitlab else "branches"),
              "I": ("Issues", "issues"),
              "M": ("Merge requests", "merge_requests") if gitlab else ("Pull requests", "pulls"),
              "W": ("Pipelines", "pipelines") if gitlab else ("Actions workflows", "actions/workflows"),
              "C": ("Commits", "repository/commits" if gitlab else "commits")}
    if not gitlab:
        routes["A"] = ("Actions runs", "actions/runs")
    while True:
        options = [("R", ">", "My projects" if gitlab else "My repositories")]
        options.extend((k, ">", v[0]) for k, v in routes.items())
        options.append(("T", "<", "Return"))
        key = ui.menu(provider + " / REST", options)
        if key == "T":
            return
        if key == "R":
            path = "/projects?membership=true" if gitlab else "/user/repos"
        else:
            name = ui.ask("Group/project" if gitlab else "Owner/repository",
                          default=ui.data.get("project:" + provider, ""))
            parts = name.split("/")
            require((len(parts) >= 2 if gitlab else len(parts) == 2) and all(
                re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", p) for p in parts), "Invalid project name.")
            ui.remember("project:" + provider, name)
            base = "/projects/" + quote(name, safe="") if gitlab else "/repos/" + name
            path = base + "/" + routes[key][1]
        page = 1
        while True:
            result = fetch(gitlab, token, path + ("&" if "?" in path else "?") + f"per_page=10&page={page}")
            if isinstance(result, dict):
                result = result.get("workflow_runs", result.get("workflows"))
            require(isinstance(result, list), "Unexpected listing.")
            ui.event("api_read_ok")
            print(provider, "| Page", page)
            for row in result:
                fields = ("id", "number", "iid", "full_name", "path_with_namespace", "name", "title",
                          "ref", "state", "status", "conclusion", "sha")
                print(json.dumps({k: str(row[k])[:140] for k in fields if row.get(k) is not None},
                                 ensure_ascii=True).replace(token, "[hidden]"))
            if not result:
                print("No more results.")
            nav = [("T", "<", "Return to API")]
            if len(result) == 10:
                nav.insert(0, ("N", ">", "Next page"))
            if page > 1:
                nav.insert(0, ("P", "<", "Previous page"))
            action = ui.menu("Results", nav)
            if action == "T":
                break
            page += 1 if action == "N" else -1
