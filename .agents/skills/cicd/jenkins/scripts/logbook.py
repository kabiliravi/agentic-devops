# SPDX-License-Identifier: GPL-3.0-or-later
"""Only call event() with fixed labels, numeric status and catalog identifiers."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import secrets
import shutil
import tempfile
import sys
import terminal as ui

root = current = None
NAME = re.compile(r"\d{8}-\d{6}-[0-9a-f]{12}\.log")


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


def read(path):
    if path not in files():
        raise OSError
    with path.open("rb") as stream:
        text = stream.read(524288).decode("ascii", "replace")
    return [re.sub("[^ -~]", "?", line) for line in text.splitlines()] or ["(empty)"]


def remove(path):
    global current
    if path not in files():
        raise OSError
    path.unlink()
    if current == path:
        current = None


def matches(lines, term, case, regex):
    if not term:
        return {}
    pattern = re.compile(term if regex else re.escape(term), 0 if case else re.I)
    hits = {}
    for idx, line in enumerate(lines):
        spans = [m.span() for m in pattern.finditer(line) if m.end() > m.start()]
        if spans:
            hits[idx] = spans
    return hits


def search(lines, term, case, regex):
    if not regex or not term:
        return matches(lines, term, case, regex)
    # Bound regex evaluation time even for patterns with catastrophic backtracking.
    import subprocess
    import json
    try:
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve())],
                                input=json.dumps([lines, term, case]), text=True,
                                capture_output=True, timeout=2)
        if result.returncode:
            raise ValueError
        return {int(k): v for k, v in json.loads(result.stdout).items()}
    except (subprocess.TimeoutExpired, ValueError, RecursionError):
        raise ValueError("Invalid or slow regex") from None


def highlight(line, spans, left, width, selected):
    visible = line[left:left+width].ljust(width)
    bg = "30;46" if spans else "30;47" if selected else "0"
    pos = 0
    result = ""
    for a, b in spans:
        start, end = max(0, a-left), min(width, b-left)
        if end <= start:
            continue
        result += ui.paint(visible[pos:start], bg) + ui.paint(visible[start:end], "1;30;43")
        pos = end
    return result + ui.paint(visible[pos:], bg)


def view():
    try:
        logs = files()
        if not logs:
            print("No local session logs available.")
            return
        if not ui.LIVE or not sys.stdout.isatty():
            print("Use an interactive terminal for keyboard navigation. Latest events:")
            print("\n".join(read(logs[0])[-15:]))
            return
        sys.stdout.write("\033[?1049h\033[?25l")
        try:
            browse(logs)
        finally:
            sys.stdout.write("\033[0m\033[?25h\033[?1049l")
            sys.stdout.flush()
    except OSError:
        print("Cannot access this log. Check local file permissions.")


def browse(logs):
    index = cursor = left = top = 0
    term = message = ""
    case = regex = False
    lines = read(logs[0])
    hits = {}
    while logs:
        columns, rows = shutil.get_terminal_size()
        width, height = max(6, columns-12), max(1, rows-7)
        cursor = min(len(lines)-1, max(0, cursor))
        top = min(max(0, len(lines)-height), max(cursor-height+1, min(top, cursor)))
        left = max(0, min(left, max(map(len, lines))-1))
        thumb = max(1, height * height // max(len(lines), height))
        start = top * (height-thumb) // max(1, len(lines)-height)
        title = f" {logs[index].name}  {index+1}/{len(logs)}  READ ONLY "
        frame = [ui.paint("+" + title[:width+7].ljust(width+7, "-") + "+")]
        for row in range(height):
            i = row + top
            marker = ">" if i == cursor else " "
            num = str(i+1) if i < len(lines) else ""
            if i in hits and not ui.COLOR:
                marker = "*"
            content = highlight(lines[i] if num else "", hits.get(i, []), left, width, i == cursor)
            frame.append(f"|{marker}{num:>5} " + content + ("#" if start <= row < start+thumb else "|"))
        frame.append("+" + "-"*(width+7) + "+")
        frame += [ui.paint(s[:columns-1], "1;33") for s in (
            f"Line {cursor+1}/{len(lines)}  Col {left+1}  {len(hits)} hits  {'Case' if case else 'Ignore case'}  {'Regex' if regex else 'Literal'}  {term}",
            "Arrows scroll | PgUp/PgDn | Home/End | Tab next log | U reload",
            "/ search | C case | R regex | N/P next/prev hit | D delete | Q back",
            message or "Ctrl+K return | Ctrl+U home | Ctrl+O Jenkins | Ctrl+R API")]
        sys.stdout.write("\033[H\033[2J" + "\n".join(frame))
        sys.stdout.flush()
        k = ui.key().lower()
        message = ""
        if k in ("q", "esc", "\x0b", "\x07"):
            return
        if k in ui.SHORTCUTS:
            ui.command(ui.SHORTCUTS[k])
        if k in ("up", "down", "pgup", "pgdn", "home", "end"):
            cursor += {"up": -1, "down": 1, "pgup": -height, "pgdn": height,
                       "home": -cursor, "end": len(lines)}[k]
        elif k in ("left", "right"):
            left += 1 if k == "right" else -1
        elif k in ("n", "p") and hits:
            ordered = sorted(hits, reverse=k == "p")
            cursor = next((i for i in ordered if (i > cursor if k == "n" else i < cursor)), ordered[0])
            left = max(0, hits[cursor][0][0]-width//2)
        elif k in ("/", "c", "r", "tab", "d", "u"):
            if k == "/":
                try:
                    term = ui.ask("Find (empty clears): ")[:128]
                except ui.Jump as nav:
                    if str(nav) != "back":
                        raise
                    continue
            elif k == "c":
                case = not case
            elif k == "r":
                regex = not regex
            else:
                if k == "d":
                    print("\r\nPermanently delete this local log? Press Y to confirm.", end="", flush=True)
                    if ui.key().lower() != "y":
                        continue
                    remove(logs.pop(index))
                    if not logs:
                        return
                index = (index + int(k == "tab")) % len(logs)
                lines = read(logs[index])
                top = left = cursor = 0
            try:
                hits = search(lines, term, case, regex)
                if hits:
                    cursor = min(hits)
                    left = max(0, hits[cursor][0][0]-width//2)
            except ValueError:
                message, hits = "Invalid or slow regex. Edit with / or toggle R.", {}


if __name__ == "__main__":
    import json
    lines, term, case = json.load(sys.stdin)
    print(json.dumps(matches(lines, term, case, True)))
