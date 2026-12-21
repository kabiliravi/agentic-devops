# SPDX-License-Identifier: GPL-3.0-or-later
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
    return {key: ("X" if key == "0" else codes[int(key)-1] if key.isdigit() else key)
            for key in choices}


def menu(title, choices):
    display = letters(title, choices)
    print("\n" + ui.paint(title))
    for key, label in choices.items():
        icon = ICONS.get("0" if key == "0" else display[key], "🔹") if ui.ICONS else ">"
        print(" ", icon, ui.paint("[" + display[key] + "]", "1;32"), label)
    print(ui.paint(ui.HELP, "35"))
    field = {"REST API": "api", "Guided requests": "guided", "Request body": "body_kind",
             "Bitbucket token": "token_kind", "Git checkout authentication": "checkout"}.get(title)
    if title.startswith("Git access"):
        field = "guide"
    while True:
        if field:
            answer = session.choice(field, choices, display)
        else:
            answer = ui.ask("Choose > ", single="HTTP" not in choices).strip().upper() or "0"
        key = next((k for k, letter in display.items() if letter == answer), answer)
        if key in choices:
            if field and key.isdigit() and key != "0":
                session.remember(field, key)
            logbook.event("MENU", "selected " + display[key])
            return key
        print("Choose a displayed key.")
