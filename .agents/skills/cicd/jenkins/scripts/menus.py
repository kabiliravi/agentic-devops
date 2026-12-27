# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import os
import shutil
import sys
import textwrap

from session import session
import terminal as ui
import logbook

LETTERS = {"JENKINS": "MPI", "REST API": "JMPCG", "Guided requests": "CSQFMTWA",
           "Request body": "EFJTMO", "Git checkout authentication": "PENS",
           "Git access": "MU", "Bitbucket token": "RP"}
ICONS = {"A": "🧭", "B": "🚀", "C": "🛠", "D": "⏸", "E": "▶", "G": "🔑",
         "J": "🩺", "H": "💚", "L": "🔐", "P": "📋", "Z": "📜", "0": "↩",
         "V": "🔍", "T": "📖", "Q": "🕒", "R": "🔄", "F": "📂", "I": "📦",
         "S": "🔒", "O": "📄", "M": "🖥", "N": "🔌", "U": "💻", "W": "👁",
         "K": "🧩", "Y": "📅", "HTTP": "⚠"}


def letters(title, choices):
    codes = next((v for t, v in LETTERS.items() if title.startswith(t)),
                 "FUNKWYI" if "J" in choices and "B" in choices else "HSU")
    return {key: ("Esc" if key == "0" else codes[int(key)-1] if key.isdigit() else key)
            for key in choices}


class ExitCLI(Exception):
    """Leave every nested menu without running another action."""


def footer(level, back):
    rows = [("@", "AI help / customize (LangChain)", "?"), ("Z / Ctrl+G", "Open log viewer", "\U0001f4dc")]
    if level != "home":
        rows.append(("Esc / Ctrl+K", back, "\u21a9"))
        if level == "connected":
            rows.append(("Ctrl+O", "Back to Jenkins menu", "\U0001f5a5"))
        if level != "controller":
            rows.append(("Ctrl+U", "Back to main menu", "\U0001f3e0"))
    rows.append(("X", "Back to skills" if os.getenv("SKILL_RETURN_TO") == "skills" else "Exit CLI", "\U0001f6aa"))
    return rows


def render_rows(rows, columns):
    # Emoji width varies by console and font. Position the shortcut by terminal
    # column instead of estimating how many cells each glyph occupies.
    icons = ui.ICONS and ui.LIVE and sys.stdout.isatty()
    key_column = 6 if icons else 4
    key_width = max(len(row[0].partition(" / ")[0]) for row in rows if row) + 2
    label_column = key_column + key_width + 2
    available = max(10, columns - label_column - 1)
    for row in rows:
        if row is None:
            print(ui.paint("  " + "-" * max(1, min(columns - 4, 54)), "2;36"))
            continue
        shortcut, label, icon, color = row
        key, _, alternate = shortcut.partition(" / ")
        if alternate:
            label += " (" + alternate + ")"
        prefix = f"  {icon}\033[{key_column+1}G" if icons else "  > "
        badge = f"[{key}]".ljust(key_width)
        lines = textwrap.wrap(label, available, break_on_hyphens=False) or [""]
        print(prefix + ui.paint(badge, "30;106") + "  " + lines[0])
        for line in lines[1:]:
            print(" " * label_column + line)


def menu(title, choices, *, level="connected"):
    display = letters(title, choices)
    live = ui.LIVE and sys.stdout.isatty()
    rows = [(display[key], label, ICONS.get(display[key], "\U0001f539"), "1;32")
            for key, label in choices.items() if key not in ("0", "Z")]
    if level == "connected" and title != "REST API":
        rows.append(("Ctrl+R", "REST API explorer", ICONS["A"], "35"))
    rows.append(None)
    for shortcut, label, icon in footer(level, choices.get("0", "Back")):
        rows.append((shortcut, label, icon, "1;31" if shortcut == "X" else "1;36"))
    if live:
        from runtime import ui as controls
        options = [(r[0].partition(" / ")[0], r[2], r[1]) for r in rows if r]
    else:
        print("\n" + ui.paint(title))
        render_rows(rows, shutil.get_terminal_size().columns)
    field = {"REST API": "api", "Guided requests": "guided", "Request body": "body_kind",
             "Bitbucket token": "token_kind", "Git checkout authentication": "checkout"}.get(title)
    if title.startswith("Git access"):
        field = "guide"
    while True:
        try:
            if live and not (field and (field in session.restore or ui.pending)):
                default = (session.scope or {}).get(field, "") if field else ""
                def read_shortcut():
                    key = ui.key()
                    if key.upper() == "H" and "HTTP" in choices:
                        typed = "H" + ui.ask("Choose > H").strip().upper()
                        return "HTTP_CONFIRMED" if typed == "HTTP" else typed
                    return key

                answer = controls.menu_key(title, options, read_shortcut, display.get(default, ""), ui.paint)
                if answer == "HTTP":
                    if ui.ask("Type HTTP to accept the risk > ").strip().upper() != "HTTP":
                        continue
                elif answer == "HTTP_CONFIRMED":
                    answer = "HTTP"
                nav = {"ESC": "back", "CTRL+R": "api", "CTRL+U": "home", "CTRL+O": "jobs"}
                if answer in nav or answer in ui.SHORTCUTS:
                    ui.command(nav.get(answer) or ui.SHORTCUTS[answer])
                    continue
                if field:
                    ui.history.append(("Choose > ", answer))
            elif field:
                answer = session.choice(field, choices, display)
            else:
                answer = ui.ask("Choose > ", single="HTTP" not in choices).strip().upper() or "0"
        except ui.Jump as nav:
            if str(nav) != "back":
                raise
            if level == "home":
                continue
            return "0"
        if answer.startswith("?"):
            from runtime import ui as controls
            for row in rows:
                if row and answer[1:] in ("", row[0].partition(" / ")[0].upper()):
                    controls.menu_help(title, (row[0], row[2], row[1]), "jenkins")
            continue
        if answer == "@":
            from skill_ai import help_session
            help_session("jenkins")
            continue
        if answer == "Z":
            if field and ui.history:
                ui.history.pop()
            logbook.view()
            continue
        if answer == "X":
            raise ExitCLI
        key = next((k for k, letter in display.items() if letter == answer), answer)
        if key in choices:
            if field and key != "0" and (key.isdigit() or field == "guide"):
                session.remember(field, key)
            logbook.event("MENU", "selected " + display[key])
            return key
        print("Choose a displayed key.")
