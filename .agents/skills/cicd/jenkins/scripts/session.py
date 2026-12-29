# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Local, allowlisted operator defaults. Never record a prompt transcript."""
import ipaddress
import json
import os
from pathlib import Path
import re
from terminal import ask as input
import tempfile

FIELDS = {"deployment_target", "job", "folder", "number", "source", "branch", "script", "port", "war",
          "method", "api", "guided", "copy", "checkout", "guide", "ssh_host", "ssh_port", "ssh_repo",
          "checkout_dir", "checkout_file", "diagnostic_build", "agent_label", "probe_job", "body_kind", "token_kind", "resource", "remote_dir"}
ACTIONS = set("1234567QCEDBPAHGJR") | {"install", "connect"}
STAGES = {"draft", "menu", "submitted"}


def safe(field, value):
    if field not in FIELDS or not isinstance(value, str) or len(value) > 2048 or not value.isprintable():
        return False
    if field == "deployment_target":
        return bool(re.fullmatch(r"[0-9a-f]{24} [A-Za-z_][A-Za-z0-9_.-]{0,62}[$]?@[A-Za-z0-9][A-Za-z0-9.-]{0,252}:[0-9]{1,5}",value))
    if field in ("job", "folder", "copy"):
        return bool(re.fullmatch(r"[A-Za-z0-9_./ -]*", value))
    if field == "resource":
        return bool(re.fullmatch(r"(?:(?:job|view)/[A-Za-z0-9_. -]+/)*(?:lastBuild|lastSuccessfulBuild|[0-9]+|queue|computer|pluginManager)?/?", value.rstrip("/") + ("/" if value else "")))
    if field == "diagnostic_build":
        return value == "lastBuild" or bool(re.fullmatch("[0-9]+", value))
    if field == "guided" and value in ("B","P"):
        return True
    if field == "guide" and value in ("E", "B"):
        return True
    if field in ("port", "ssh_port", "number", "api", "guided", "checkout", "guide", "token_kind", "body_kind"):
        return bool(re.fullmatch("[0-9]+", value))
    if field == "method":
        return value in ("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD")
    if field == "ssh_host":
        if ":" in value and "%" not in value:
            try:
                ipaddress.IPv6Address(value)
                return True
            except ValueError:
                return False
        return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value))
    if field == "ssh_repo" and not value.startswith("ssh://git@"):
        return False
    if field in ("source", "ssh_repo") and ("://" in value or value.startswith("git@")):
        from scm import parse_source
        from controller import Problem
        try:
            parse_source(value)
            return not re.search(r"[%](?:0a|0d|40|3f|23)", value, re.I)
        except (ValueError, Problem):
            return False
    return not re.search(r"[@?#\r\n]|://", value)


class Session:
    def __init__(self):
        self.path = None
        self.data = {}
        self.restore = {}
        self.scope = None

    def start(self, directory=None):
        self.__init__()
        if directory is None and os.getenv("JENKINS_NO_STATE"):
            return
        try:
            root = directory or Path.home() / ".jenkins-cli"
            root.mkdir(mode=0o700, exist_ok=True)
            if root.is_symlink() or (os.name != "nt" and (
                    root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077)):
                raise OSError
            self.path = root / "session.json"
            if self.path.is_symlink():
                raise OSError
            if not self.path.exists():
                return
            if self.path.stat().st_size > 1048576:
                raise ValueError
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.validate(data)
            self.data = data
        except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
            print("Ignoring unreadable Jenkins session. Starting fresh.")
        except OSError:
            self.path = None
            print("Private session storage unavailable. Continuing without saved defaults.")

    @staticmethod
    def validate(data):
        from controller import normalize, Problem
        if not isinstance(data, dict) or set(data) != {"last", "defaults"}:
            raise ValueError
        last = data["last"]
        if set(last) != {"url", "action", "stage", "fields", "login"} or type(last["login"]) is not bool:
            raise ValueError
        if last["action"] not in ACTIONS or last["stage"] not in STAGES:
            raise ValueError
        if (last["url"] == "local") != (last["action"] == "install"):
            raise ValueError
        rows = [last["fields"]]
        for url, actions in data["defaults"].items():
            try:
                if url != "local" and normalize(url) != url:
                    raise ValueError
            except Problem:
                raise ValueError from None
            if not set(actions).issubset(ACTIONS):
                raise ValueError
            rows.extend(actions.values())
        if last["action"] not in data["defaults"][last["url"]]:
            raise ValueError
        if not all(safe(k, v) for row in rows for k, v in row.items()):
            raise ValueError

    @property
    def last(self):
        return self.data.get("last", {})

    def save(self):
        if not self.path:
            return
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                             delete=False) as stream:
                temp = Path(stream.name)
                json.dump(self.data, stream, ensure_ascii=True)
            os.replace(temp, self.path)
        except OSError:
            self.path = None
            print("Could not update session. Check Jenkins before retrying any unfinished action.")
        finally:
            if temp and temp.exists():
                try:
                    temp.unlink()
                except OSError:
                    pass

    def clear(self):
        if self.path:
            try:
                self.path.unlink(missing_ok=True)
            except OSError:
                print("Could not remove local session.")
                return
        self.data = {}
        self.scope = None
        self.restore = {}
        print("Local Jenkins defaults and resume point cleared.")

    def begin(self, url, action, login=False, resume=False):
        if not self.path or action not in ACTIONS:
            return
        last = self.last
        same = last.get("url") == url and last.get("action") == action
        self.restore = dict(last["fields"]) if resume and same and last["stage"] == "draft" else {}
        self.scope = self.data.setdefault("defaults", {}).setdefault(url, {}).setdefault(action, {})
        self.data["last"] = dict(url=url, action=action, login=bool(login),
                                 stage="draft", fields=dict(self.restore))
        self.save()

    def stage(self, value):
        if self.scope is not None:
            self.last["stage"] = value
            self.restore = {}
            self.save()

    def forget_job(self, name):
        if self.scope is None:
            return
        for fields in (self.scope, self.restore, self.last["fields"]):
            if fields.get("job") == name:
                fields.pop("job", None)
                fields.pop("number", None)
        self.save()

    def remember(self, field, value):
        if self.scope is None or not safe(field, value):
            return
        dependent = {"source": ("branch", "script", "checkout", "ssh_repo"),
                     "job": ("number",), "guided": ("number", "job", "copy")}
        if self.scope.get(field) != value:
            for child in dependent.get(field, ()):
                self.scope.pop(child, None)
                self.restore.pop(child, None)
                self.last["fields"].pop(child, None)
        self.scope[field] = value
        self.last["fields"][field] = value
        self.save()

    def ask(self, field, label, fallback="", automatic=True):
        if field == "source" and not self.restore.get(field, "").startswith(("https://", "ssh://", "git@")):
            automatic = False
        if automatic and field in self.restore:
            value = self.restore.pop(field)
            print("Resumed |", label, value)
            return value
        default = (self.scope or {}).get(field, fallback)
        if field == "job" and not default and self.last:
            actions = self.data["defaults"][self.last["url"]]
            if self.last["action"] == "J":
                default = next((actions[other]["job"] for other in ("B", "P", "E", "C")
                                if other in actions and "job" in actions[other]), fallback)
        suffix = f" [{default}]" if default else ""
        answer = input(label + suffix + ": ", record=True).strip()
        if answer == "!":
            return ""
        return answer or default

    def choice(self, field, choices, display):
        saved = self.restore.pop(field, "")
        if saved in choices and saved != "0":
            print("Resumed |", choices[saved])
            return saved
        default = (self.scope or {}).get(field, "")
        if default in choices and default != "0":
            return input(f"Choose [{display[default]}] > ", single=True, record=True).strip().upper() or default
        return input("Choose > ", single=True, record=True).strip().upper() or "0"


session = Session()
