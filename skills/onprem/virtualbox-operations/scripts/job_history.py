"""Private, per-attempt workflow journals. Drafts are suggestions, never approvals."""
import json
import os
import re
import stat
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backup_prompts import confirm
from checkpoint import checksum
from console_ui import ask, say

FIELDS = {"distribution", "profile", "name", "medium", "digest", "method", "cpu",
          "ram", "disk", "hostname", "login", "uuid", "directory"}
STATES = ("unfinished", "success", "failed")
PAGE = 8


def private(path, directory=False):
    meta = path.lstat()
    return ((stat.S_ISDIR(meta.st_mode) if directory else
             stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_size <= 32768)
            and not getattr(meta, "st_file_attributes", 0) & 1024
            and (os.name == "nt" or (meta.st_uid == os.getuid() and not meta.st_mode & 0o077)))


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class History:
    def __init__(self, home=None):
        import socket
        home = home or Path.home()
        self.machine = checksum([socket.gethostname(), str(home)])
        self.root = home / ".virtualbox-operations"
        self.root.mkdir(mode=0o700, exist_ok=True)
        if not private(self.root, True):
            raise ValueError("Use a private, unlinked job directory.")

    def path(self, key):
        if not re.fullmatch("[0-9a-f]{32}", key):
            raise ValueError("Invalid job identifier.")
        return self.root / (key + ".json")

    def read(self, path):
        if not private(path):
            raise ValueError
        data = json.loads(path.read_text(encoding="utf8"))
        if not isinstance(data, dict) or data.get("machine") != self.machine:
            raise ValueError
        draft = data["draft"]
        if (data["id"] != path.stem or data["status"] not in STATES
                or not all(isinstance(data[k], str) and data[k].isprintable()
                           for k in ("role", "action", "stage", "updated", "started"))
                or not isinstance(draft, dict) or set(draft) - FIELDS
                or not all(isinstance(v, str) and v.isprintable() for v in draft.values())):
            raise ValueError
        return data

    def records(self):
        rows = []
        for path in self.root.glob("*.json"):
            if not re.fullmatch("[0-9a-f]{32}", path.stem):
                continue
            try:
                rows.append(self.read(path))
            except (ValueError, OSError, KeyError, TypeError, RecursionError):
                say("Skipped invalid or foreign job", path.name)
        return sorted(rows, key=lambda row: row["updated"], reverse=True)

    def save(self, row):
        row["updated"] = timestamp()
        fd, tmp = tempfile.mkstemp(dir=self.root)
        try:
            with os.fdopen(fd, "w", encoding="utf8") as stream:
                json.dump(row, stream, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, self.path(row["id"]))
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def start(self, role, action, previous=None):
        row = dict(id=uuid.uuid4().hex, machine=self.machine, role=role, action=action,
                   status="unfinished", started=timestamp(), stage="Starting", draft={})
        if previous and (previous["role"], previous["action"]) == (role, action):
            row["draft"].update(previous["draft"])
            if previous["status"] == "unfinished":
                row = previous.copy()
                row["draft"] = dict(previous["draft"])
        self.save(row)
        return Job(self, row)

    def delete(self, rows):
        if not rows:
            return
        say("Delete", len(rows), "displayed matching job record(s) only. No VM or media changes. Irreversible.")
        if not confirm("Type DELETE to continue: ", "DELETE"):
            return
        token = "ERASE " + str(len(rows))
        if not confirm("Final confirmation. Type " + token + ": ", token):
            return
        for row in rows:
            path = self.path(row["id"])
            if self.read(path) != row:
                raise ValueError("Job changed. Refresh history.")
            path.unlink()


class Job:
    def __init__(self, history, row):
        self.history = history
        self.row = row

    def update(self, stage, **values):
        if set(values) - FIELDS or any(not str(value).isprintable() for value in values.values()):
            raise ValueError("Unsupported draft field.")
        self.row["stage"] = stage
        self.row["draft"].update({k: str(v) for k, v in values.items()})
        self.history.save(self.row)

    def finish(self, status):
        self.row["status"] = status
        self.history.save(self.row)


def panel(history, labels, role=None):
    index, query, mode = 0, "", "unfinished"
    while True:
        all_rows = history.records()
        rows = [r for r in all_rows if (not role or role == r["role"])
                and (mode == "all" or mode == r["status"] or
                     mode == "finished" and r["status"] != "unfinished")
                and query in (summary(r, labels) + " " + str(r["draft"])).casefold()]
        index = min(index, max(0, (len(rows)-1)//PAGE))
        page = rows[index*PAGE:(index+1)*PAGE]
        say("Jobs", role or "all roles", mode, "search", ascii(query), "page", index+1,
            "of", max(1, (len(rows)+PAGE-1)//PAGE), "matches", len(rows))
        for i, r in enumerate(page, 1):
            say(i, summary(r, labels), icon="•")
        for key, label in (("U", "Unfinished"), ("F", "Finished"), ("S", "Successful"),
                           ("X", "Failed"), ("A", "All"), ("/", "Search or clear"),
                           ("P", "Previous"), ("N", "Next"), ("D", "Delete all matching across pages"),
                           ("B", "Back"), ("M", "Main menu")):
            say(key, label, icon="•")
        key = ask("Job number or command: ").strip().lower()
        if key in ("", "b"):
            return
        if key == "m":
            import navigation as nav
            raise nav.Jump(nav.MAIN)
        if key in ("u", "f", "s", "x", "a"):
            mode = dict(u="unfinished", f="finished", s="success", x="failed", a="all")[key]
            index = 0
        elif key == "/":
            query = ask("Search text (Enter clears): ").strip().casefold()
            index = 0
        elif key in ("p", "n"):
            index = max(0, index + (1 if key == "n" else -1))
        elif key == "d":
            history.delete(rows)
        elif key in [str(i+1) for i in range(len(page))]:
            row = page[int(key)-1]
            say(summary(row, labels))
            for field, value in row["draft"].items():
                say(field, ascii(value))
            can_resume = row["status"] != "success" and not (
                row["action"] == "create" and row["draft"].get("uuid"))
            if row["action"] == "create" and row["draft"].get("uuid"):
                say("Registration attempted. Inspect the recorded UUID and files before any new creation.")
            if can_resume:
                say("R", "Resume with fresh checks and approvals", icon="•")
            say("D", "Delete this record", icon="•")
            say("B", "Back", icon="•")
            choice = ask("Choose: ").strip().lower()
            if choice == "d":
                history.delete([row])
            elif choice == "r" and can_resume:
                return row


def summary(row, labels):
    return " | ".join([row["updated"][:19] + " UTC", row["role"], row["status"],
                       labels.get(row["action"], row["action"]), row["stage"],
                       row["draft"].get("name", row["draft"].get("uuid", ""))])
