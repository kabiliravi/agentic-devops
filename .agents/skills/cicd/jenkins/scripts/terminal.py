# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Windows console and POSIX terminal controls. Redirected input stays line based."""
import builtins
import subprocess
from contextlib import contextmanager
import os
import sys
import shutil
import getpass
import warnings


def detect():
    if os.getenv("JENKINS_PLAIN") or not (sys.stdin.isatty() and sys.stdout.isatty()) or (os.name != "nt" and os.getenv("TERM") == "dumb"):
        return False
    if os.name == "nt":
        import ctypes
        kernel = ctypes.windll.kernel32
        import msvcrt
        try:
            handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdout.fileno()))
        except (OSError, ValueError, AttributeError):
            return False
        mode = ctypes.c_ulong()
        return bool(kernel.GetConsoleMode(handle, ctypes.byref(mode)) and
                    kernel.SetConsoleMode(handle, mode.value | 4))
    return True


def refresh():
    global LIVE, COLOR, ICONS
    LIVE = detect()
    COLOR = LIVE and "NO_COLOR" not in os.environ
    ICONS = LIVE and (sys.stdout.encoding or "").lower() == "utf-8"


@contextmanager
def external_console():
    """OpenSSH can reset the Windows console output mode even on failure."""
    try:
        yield
    finally:
        refresh()


def run_external(*args, **kwargs):
    with external_console():
        return subprocess.run(*args, **kwargs)


refresh()
SHORTCUTS = {"\x0b": "back", "\x15": "home", "\x0f": "jobs", "\x12": "api", "\x07": "logs"}
HELP = "Ctrl+K Back | Ctrl+U Home | Ctrl+O Jenkins | Ctrl+R API | Ctrl+G Logs"
pending = []
history = []


class Jump(Exception):
    pass


def paint(text, code="1;36"):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def key():
    if os.name == "nt":
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return {"H": "up", "P": "down", "K": "left", "M": "right", "I": "pgup",
                    "Q": "pgdn", "G": "home", "O": "end", "S": "delete"}.get(msvcrt.getwch(), "")
    else:
        import termios
        import tty
        import select
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd, termios.TCSANOW)
            raw = os.read(fd, 1)
            if not raw:
                raise EOFError
            if raw == b"\x1b":
                while len(raw) < 8 and select.select([fd], [], [], .035)[0]:
                    raw += os.read(fd, 1)
                    if len(raw) >= 3 and (raw[-1:] == b"~" or raw[-1:].isalpha()):
                        break
                return {b"[A": "up", b"[B": "down", b"[D": "left", b"[C": "right",
                        b"[5~": "pgup", b"[6~": "pgdn", b"[H": "home", b"[F": "end",
                        b"[3~": "delete"}.get(raw[1:], "esc")
            if raw[0] >= 192:
                raw += os.read(fd, 1 if raw[0] < 224 else 2 if raw[0] < 240 else 3)
            ch = raw.decode("utf-8", "replace")
        finally:
            termios.tcsetattr(fd, termios.TCSANOW, old)
    if ch == "\x03":
        raise KeyboardInterrupt
    if ch in ("\x04", "\x1a"):
        raise EOFError
    return {"\r": "enter", "\n": "enter", "\t": "tab", "\x1b": "esc",
            "\x08": "bs", "\x7f": "bs"}.get(ch, ch)


def reset():
    history.clear()
    pending.clear()


def back():
    if not history:
        return False
    history.pop()
    pending[:] = history
    history.clear()
    return True


def command(action):
    if action == "logs":
        from logbook import view
        view()
        return
    raise Jump(action)


def ask(label, *, secret=False, single=False, record=False, completion=None):
    if not (secret or single or record):
        from ui import prompt_options
        completion = prompt_options(label, completion or '', '')
        if completion and LIVE and sys.stdout.isatty():
            label = ("Tab cycles | " if len(completion)>1 else "Tab completes | ") + label
    else:
        completion = None
    if record and pending:
        old, answer = pending.pop(0)
        if label.split("[")[0] == old.split("[")[0]:
            history.append((label, answer))
            return answer
        pending.clear()
    while True:
        if not LIVE or not sys.stdout.isatty():
            if secret:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    return getpass.getpass(label)
            answer = builtins.input(label)
            if answer in (":logs", ":back", ":home", ":jobs", ":api"):
                command(answer[1:])
                continue
        elif not single:
            from ui import input_line

            def read():
                k = key()
                if k in SHORTCUTS or k == "esc" or len(k) == 1:
                    return k
                return "DEL" if k == "delete" else k.upper()

            answer = ""
            while True:
                answer, hit = input_line(paint(label, "1;33"), read, completion, answer,
                                         secret, (*SHORTCUTS, "esc"))
                if hit == "ENTER":
                    break
                command(SHORTCUTS.get(hit, "back"))
        else:
            answer = ""
            while True:
                width = max(10, shutil.get_terminal_size().columns - 2)
                shown = label + ("" if secret else answer)
                sys.stdout.write("\r\033[2K" + paint(shown[-width:], "1;33"))
                sys.stdout.flush()
                char = key()
                if char in SHORTCUTS or char == "esc":
                    print()
                    command(SHORTCUTS.get(char, "back"))
                    continue
                if char == "enter":
                    print()
                    break
                if len(char) == 1 and char.isprintable():
                    answer = char
                    print("" if secret else char)
                    break
        if record and not secret:
            history.append((label, answer))
        return answer


def hidden(label):
    return ask(label, secret=True)
