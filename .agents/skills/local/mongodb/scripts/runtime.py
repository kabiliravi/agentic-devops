"""Prefer the shared UI and retain a fallback for standalone skill exports."""
from pathlib import Path
import sys

root = next((p for p in Path(__file__).resolve().parents if p.name == 'skills'), None)
if root and (root / 'common/skill_ui.py').is_file():
    sys.path.insert(0, str(root / 'common'))
    import skill_ui as ui
    if not hasattr(ui.UI, 'workflow') or not hasattr(ui, 'path_header'):
        # A reviewed older shared runtime can coexist with newer standalone files.
        sys.path.pop(0)
        import ui
else:
    import ui

Jump, UI = ui.Jump, ui.UI


def open_setup(name, host=None):
    import target
    caller = Path(__file__).resolve().parent
    folder = target.setup_root(caller.parent, name) if hasattr(target, 'setup_root') else root
    ui.open_setup(folder or root, caller, name, host)
