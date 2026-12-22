"""Private, advisory checkpoints. Never store endpoints, usernames, commands or approvals."""
import hashlib
import json
import os
import socket
import stat
import tempfile
from pathlib import Path
from console_ui import say as print


def checksum(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class State:
    def __init__(self, role, allowed, base=None):
        self.allowed = set(allowed)
        self.role = role
        self.machine = checksum([socket.gethostname(), str(Path.home())])
        base = Path.home() if base is None else base
        self.home = base
        for name in (".agentic-devops", "virtualbox-operations"):
            base = base / name
            base.mkdir(mode=0o700, exist_ok=True)
            info = base.lstat()
            if (not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024
                    or (os.name != "nt" and (info.st_uid != os.getuid() or info.st_mode & 0o077))):
                raise ValueError("Unsafe checkpoint folder. Use a private account home.")
        self.path = base / (role + ".json")

    def read(self):
        if not os.path.lexists(self.path):
            return None
        try:
            meta = self.path.lstat()
            if not stat.S_ISREG(meta.st_mode) or meta.st_size > 4096 or meta.st_nlink != 1:
                raise ValueError
            blob = json.loads(self.path.read_text(encoding="utf-8"))
            data = blob["state"]
            if (checksum(data) != blob["sha256"] or data["schema"] != 1 or data["role"] != self.role
                    or data["machine"] != self.machine or data["step"] not in self.allowed
                    or data["status"] not in ("pending", "review", "complete", "paused")
                    or data["section"] not in ("", "Host", "Guest", "SSH", "Webmin", "Website",
                                               "Database", "Application")):
                raise ValueError
            return data
        except (ValueError, TypeError, KeyError, OSError, RecursionError):
            print("Invalid checkpoint. Starting fresh diagnosis without replaying changes.")
            return None

    def save(self, step, status, section=""):
        if step not in self.allowed:
            raise ValueError("Unknown workflow step")
        if getattr(self, "job", None) and section and status == "pending":
            self.job.update(section)
        data = dict(schema=1, role=self.role, machine=self.machine, step=step, status=status, section=section)
        fd, path = tempfile.mkstemp(dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"state": data, "sha256": checksum(data)}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(path, self.path)
        finally:
            if os.path.exists(path):
                os.unlink(path)
