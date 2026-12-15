"""Terminal-only presentation. Keep reports, pipes and machine protocols plain."""
import builtins
from contextlib import contextmanager
import os
import re
import shutil
import sys
import threading
import time

WINDOWS = os.name == "nt"
ICONS = {"title": "🖥", "ok": "✅", "error": "❌", "warn": "⚠", "info": "ℹ",
         "prompt": "➜", "backup": "💾", "network": "🌐", "cpu": "⚙", "wait": "⏳"}
COLORS = {"title": "1;36", "ok": "1;32", "error": "1;31", "warn": "1;33",
          "prompt": "1;36", "info": "36", "backup": "35", "network": "34",
          "cpu": "36", "key": "1;36", "wait": "33"}
_lock = threading.RLock()
_active = False
_visible = False


def terminal(stream):
    if os.environ.get("VBOX_PLAIN") or os.environ.get("NO_COLOR") or os.getenv("TERM") == "dumb":
        return False
    if not getattr(stream, "isatty", lambda: False)():
        return False
    if WINDOWS:
        try:
            import ctypes
            import msvcrt
            kernel = ctypes.windll.kernel32
            handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
            mode = ctypes.c_ulong()
            return bool(kernel.GetConsoleMode(handle, ctypes.byref(mode)) and
                        (mode.value & 4 or kernel.SetConsoleMode(handle, mode.value | 4)))
        except (AttributeError, OSError, ValueError):
            return False
    return True


def unicode_ok(stream):
    return not os.getenv("VBOX_ASCII") and (getattr(stream, "encoding", "") or "").lower().replace("-", "") == "utf8"


def paint(text, kind):
    return "\033[" + COLORS[kind] + "m" + text + "\033[0m"


def styled(text, stream, kind=None, icon=None):
    if not text or not terminal(stream):
        return text
    body = text.lstrip("\n")
    leading = text[:len(text)-len(body)]
    if icon is not None:
        key, label = body.split(None, 1)
        symbol = icon + "  " if unicode_ok(stream) else ""
        title = paint(label, kind) if kind else label
        return leading + paint(key.rjust(2), kind or "key") + "  " + symbol + title
    if not kind and "\n" in body:
        return leading + "\n".join(styled(line, stream) for line in body.split("\n"))
    if not kind:
        menu = re.match(r"^(\d{1,2}|[A-Za-z])(\.? +)(.+)$", body)
        if menu and (menu[1].isdigit() or menu[1] in "RGBT" or len(menu[2]) > 1):
            symbol = {"0": "🚪", "T": "🧰", "G": "🌿", "B": "🔙", "R": "🔄"}.get(menu[1], "🔹")
            prefix = symbol + "  " if unicode_ok(stream) else ""
            return leading + paint(menu[1].rjust(2), "key") + "  " + prefix + menu[3]
        if re.search(r"^(Step stopped|Setup stopped|STOP\b|Stopped\b|FAIL\b|ERROR\b|Failed\b|Installer did not)", body, re.I):
            kind = "error"
        elif re.search(r"^(WARNING|Review|REVIEW REQUIRED|Conflict|Missing|Incomplete|Cancelled|Unrecognized|Step review|Recheck|Confirm|Requires|A failed|Still unavailable)\b|\bunverified\b", body, re.I):
            kind = "warn"
        elif re.search(r"^(PASS|OK|Verified|Detected|Step complete|Owner session verified|Handoff verified|SHA-256 verified|Backup folder|Saved configuration)\b|\bPASS\b", body):
            kind = "ok"
        elif body.startswith(("VirtualBox Operations", "Repository menu", "===", "Read-only checks", "Which resource", "Select the VM", "Session audit", "Target ", "Proposed ")):
            kind = "title"
        elif body.lstrip().startswith(("Disk ", "Attached hard disks", "Writing ", "Backup ", "Private backup")):
            kind = "backup"
        elif body.lstrip().startswith(("Slot ", "Enabled network", "Bridge ", "SSH ")):
            kind = "network"
        elif body.startswith(("vCPUs ", "CPU ", "Saved vCPUs")):
            kind = "cpu"
        elif body.startswith(("Next:", "Last local step", "Account ", "Selected ", "Service ", "Checking ")):
            kind = "info"
        else:
            return text
    icon = ICONS.get(kind, "") if unicode_ok(stream) else ""
    return leading + paint((icon + "  " if icon else "") + body, kind)


def clear_frame():
    global _visible
    if _visible:
        try:
            sys.stderr.write("\r\033[2K")
            sys.stderr.flush()
        except (OSError, ValueError):
            pass
        _visible = False


class ReportStream:
    """Mirror plain text to a private log and style only the console copy."""
    def __init__(self, output, path):
        self.output = output
        self.path = path
        self.encoding = getattr(output, "encoding", None)
        self.errors = getattr(output, "errors", None)

    def fileno(self):
        # CPython input() needs the original terminal descriptor for Readline.
        return self.output.fileno()

    def isatty(self):
        return self.output.isatty()

    def record(self, text):
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(text)

    def write(self, text):
        self.record(text)
        return self.output.write(text)

    def flush(self):
        self.output.flush()


def say(*args, sep=" ", end="\n", file=None, flush=False, kind=None, icon=None):
    stream = sys.stdout if file is None else file
    text = (" " if sep is None else sep).join(map(str, args))
    end = "\n" if end is None else end
    with _lock:
        clear_frame()
        if isinstance(stream, ReportStream):
            stream.record(text + end)
            stream = stream.output
        builtins.print(styled(text, stream, kind, icon), end=end, file=stream, flush=flush)


_editing_ready = False


def enable_editing():
    global _editing_ready
    if _editing_ready or not getattr(sys.stdin, "isatty", lambda: False)():
        return
    try:
        import readline
    except ImportError:
        return
    readline.set_auto_history(False)
    _editing_ready = True
    if "libedit" not in (readline.__doc__ or ""):
        for binding in (r'"\C-?": backward-delete-char', r'"\C-h": backward-delete-char',
                        r'"\e[3~": delete-char', r'"\e[D": backward-char',
                        r'"\e[C": forward-char', r'"\C-u": unix-line-discard'):
            readline.parse_and_bind(binding)


_UUID_PROMPT = re.compile(
    r"\bType ([A-Z]+(?: [A-Z]+)*) ([a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12})\b")


def complete_target(line, token):
    """Require the full action. Tab only supplies the remainder of the UUID."""
    action = token.rsplit(" ", 1)[0]
    return token if line and len(line) >= len(action) and token.startswith(line) else line


def windows_confirmation(token, read, echo):
    line = ""
    while True:
        char = read()
        if char in ("\r", "\n"):
            echo("\n")
            return line
        if char in ("\x00", "\xe0"):
            read()
        elif char == "\x03":
            raise KeyboardInterrupt
        elif char == "\x1a":
            raise EOFError
        elif char == "\t":
            completed = complete_target(line, token)
            echo(completed[len(line):])
            line = completed
        elif char in ("\b", "\x7f", "\x15"):
            count = len(line) if char == "\x15" else min(1, len(line))
            echo("\b \b" * count)
            line = line[:len(line)-count]
        elif char.isprintable():
            line += char
            echo(char)


def target_input(prompt, token):
    if WINDOWS:
        import msvcrt
        say(prompt, end="", kind="prompt", flush=True)
        return windows_confirmation(token, msvcrt.getwch,
                                    lambda s: builtins.print(s, end="", flush=True))
    try:
        import readline
    except ImportError:
        return builtins.input(prompt)
    old, delimiters = readline.get_completer(), readline.get_completer_delims()
    def complete(text, state):
        if not state and text == readline.get_line_buffer() and complete_target(text, token) != text:
            return token
        return None
    try:
        readline.set_completer_delims("")
        readline.set_completer(complete)
        readline.parse_and_bind("bind ^I rl_complete" if "libedit" in (readline.__doc__ or "")
                                else "tab: complete")
        return builtins.input(prompt)
    finally:
        readline.set_completer(old)
        readline.set_completer_delims(delimiters)


def ask(prompt=""):
    enable_editing()
    match = _UUID_PROMPT.search(prompt)
    if match and sys.stdin.isatty() and sys.stdout.isatty():
        return target_input(prompt + "(Tab after action) ", " ".join(match.groups()))
    # Print styling outside the line editor so cursor movement counts only typed text.
    if prompt and terminal(sys.stdout) and sys.stdin.isatty():
        kind = "warn" if re.search(r"\b(APPLY|HANDOFF|INSTALL|STOP|DELETE|PURGE|WRITE|DETACH|BACKUP)\b", prompt) else "prompt"
        say(prompt, end="", kind=kind, flush=True)
        return builtins.input("")
    return builtins.input(prompt)


def section(label, kind="title"):
    if terminal(sys.stdout):
        say("\n" + label, kind=kind)


def stage(step, total, label):
    if terminal(sys.stdout):
        say("[" + "#" * step + "-" * (total-step) + f"] {step}/{total}  {label}", kind="ok" if step == total else "wait", flush=True)


@contextmanager
def activity(label, progress=None):
    """Animate only a silent operation. Never infer percentage or success."""
    global _active, _visible
    if (_active or os.getenv("VBOX_NO_SPINNER") or
            not terminal(sys.stdout) or not terminal(sys.stderr)):
        yield
        return
    stop = threading.Event()
    start = time.monotonic()
    frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏" if unicode_ok(sys.stderr) else "|/-\\"

    def spin():
        global _visible
        index = 0
        if stop.wait(0.35):
            return
        while not stop.is_set():
            with _lock:
                seconds = int(time.monotonic() - start)
                width = max(1, shutil.get_terminal_size().columns - 1)
                prefix = frames[index % len(frames)]
                if progress is not None:
                    done, total = progress()
                    if total:
                        pct = min(100, done * 100 // total)
                        bars = pct // 5
                        prefix = (("[" + "#" * bars + "-" * (20-bars) + "] ") if width >= 55 else "") + f"{pct:3d}%"
                line = f"{prefix} {label}  {seconds}s"
                try:
                    sys.stderr.write("\r\033[2K" + paint(line[:width], "wait"))
                    sys.stderr.flush()
                except (OSError, ValueError):
                    return
                _visible = True
                index += 1
            stop.wait(0.12)

    worker = threading.Thread(target=spin, daemon=True)
    sys.stdout.flush()
    try:
        worker.start()
    except RuntimeError:
        # A terminal indicator must never prevent the underlying task.
        yield
        return
    _active = True
    try:
        yield
    finally:
        stop.set()
        worker.join()
        _active = False
        with _lock:
            clear_frame()


def download_progress(size):
    """Redraw two terminal rows. A completed transfer still needs verification."""
    stream = sys.stdout
    live = terminal(stream) and not os.getenv("VBOX_NO_SPINNER")
    next_frame = 0
    drawn = False

    def update(done, final=False):
        nonlocal drawn, next_frame
        now = time.monotonic()
        if not final and (not live or now < next_frame):
            return
        next_frame = now + 0.15
        amount = f"{done / 1_000_000:,.1f}"
        if size:
            pct = min(100, done * 100 // size)
            detail = f"{amount} / {size / 1_000_000:,.1f} MB downloaded"
        else:
            detail = f"{amount} MB downloaded (total unknown)"
        width = shutil.get_terminal_size().columns - 1
        if not live or width < 16:
            if final:
                say(detail)
            return
        title = "Downloading ISO"
        if size:
            length = min(40, width - 7)
            filled = length * pct // 100
            title = "[" + "#" * filled + "-" * (length - filled) + f"] {pct:3d}%"
        rewind = "\033[2A" if drawn else ""
        stream.write(rewind + "\r\033[2K" + paint(title, "info") +
                     "\n\r\033[2K" + detail[:width] + "\n")
        stream.flush()
        drawn = True

    return update


def hash_blocks(stream):
    """Track the bytes consumed by the caller without reading the file twice."""
    total = os.fstat(stream.fileno()).st_size
    done = 0
    with activity("Calculating SHA-256", lambda: (done, total)):
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            yield block
            done += len(block)
