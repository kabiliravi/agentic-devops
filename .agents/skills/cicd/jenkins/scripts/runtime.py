"""Prefer the shared UI and retain a fallback for standalone skill exports."""
from pathlib import Path
import sys

root = next((p for p in Path(__file__).resolve().parents if p.name == 'skills'), None)
if root and (root / 'common/skill_ui.py').is_file():
    sys.path.insert(0, str(root / 'common'))
    import skill_ui as ui
else:
    import ui

Jump, UI = ui.Jump, ui.UI


def open_setup(name, host=None):
    import terminal
    try:
        ui.open_setup(root, Path(__file__).resolve().parent, name, host)
    finally:
        terminal.refresh()
