# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Only call event() with fixed labels, numeric status and catalog identifiers."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import secrets
import tempfile
import terminal as ui

root = current = None
NAME = re.compile(r"\d{8}-\d{6}-(?:build-[0-9]{1,20}-)?[0-9a-f]{12}\.log")


def start(directory=None):
    global root, current
    current = root = None
    try:
        base = Path(directory or tempfile.gettempdir()) / "jenkins-cli-logs"
        if os.name != "nt":
            base = base.with_name(base.name + "-" + str(os.getuid()))
        base.mkdir(mode=0o700, exist_ok=True)
        if base.is_symlink() or not base.is_dir() or (os.name != "nt" and (
                base.stat().st_uid != os.getuid() or base.stat().st_mode & 0o077)):
            raise OSError
        root = base
        event("SESSION", "started")
        print("Private event logs", root)
    except OSError:
        print("Log directory unavailable. Logging disabled.")


def event(topic, detail):
    global current
    if root is None:
        return
    try:
        now = datetime.now(timezone.utc)
        if current is None or not current.exists() or current.stat().st_size >= 512000:
            current = root / (now.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(6) + ".log")
            current.touch(mode=0o600, exist_ok=False)
        if current.is_symlink() or not current.is_file():
            raise OSError
        with current.open("a", encoding="utf-8") as stream:
            stream.write(f"{now:%H:%M:%S} UTC  {topic:<12} {detail}\n")
    except OSError:
        current = None


def files():
    if not root:
        return []
    return sorted((p for p in root.iterdir() if NAME.fullmatch(p.name) and not p.is_symlink()
                   and p.is_file()), key=lambda p: p.stat().st_mtime_ns, reverse=True)


def capture(job, number, result, lines):
    """Save only the structured console projection. No raw shell, headers or environment."""
    if not root:
        print("Console summary unavailable on disk. Check private log directory permissions.")
        return
    if not re.fullmatch(r"[0-9]{1,20}", str(number)):
        return
    now = datetime.now(timezone.utc)
    target = root / (now.strftime("%Y%m%d-%H%M%S-") + f"build-{number}-" + secrets.token_hex(6) + ".log")
    data = [f"Jenkins | {job} | build #{number} | {result}", f"{now:%Y-%m-%d %H:%M:%S} UTC",
            "Filtered summary. Close with Q, then use F in Guided build for the masked console.", *lines]
    try:
        with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                       "w", encoding="ascii", errors="replace") as stream:
            stream.write("\n".join(data) + "\n")
        print("Build log saved:", target, "| Z opens the viewer, F lists logs.")
        return target
    except OSError:
        print("Unable to save build log. Check disk space and permissions.")


def view():
    from runtime import ui as viewer
    viewer.COLOR = ui.COLOR
    def source():
        nonlocal first
        rows = [('jenkins-build' if '-build-' in p.name else 'jenkins', p) for p in files()]
        if first:
            first = False
            latest = next((row for row in rows if row[0] == 'jenkins-build'), None)
            if latest:
                return [latest]
        return rows
    first = True
    viewer.view_logs(['jenkins'], viewer.key if ui.LIVE else None, source)
