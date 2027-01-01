# SPDX-License-Identifier: GPL-3.0-only
"""Reusable read-only workflow. Supply public check identifiers, never command output."""
from datetime import datetime, timezone
import re
import secrets

from runtime import ui

ACTIONS = [('G', '>', 'Guided check'), ('I', '#', 'Run history'), ('L', '?', 'Latest run log')]
RESULTS = {'found', 'missing', 'passed', 'failed', 'unknown', 'skipped'}


def run_folder(app):
    parent = ui.log_folder(app.slug)
    parent.mkdir(mode=0o700, exist_ok=True)
    if not ui.private(parent):
        raise OSError('Unsafe log directory')
    return parent / 'runs'


def record(app, operation, checks):
    """Create a separate receipt for each completed observation."""
    rows = [operation]
    if not re.fullmatch('[a-z][a-z0-9_-]{0,63}', operation):
        raise ValueError('Expected a fixed operation code')
    for name, status in checks:
        if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.+-]*', name) or status not in RESULTS:
            raise ValueError('Expected a public check name and fixed status')
        rows.append(f'{name} | {status}')
    folder = run_folder(app)
    folder.mkdir(mode=0o700, exist_ok=True)
    if not ui.private(folder):
        raise OSError('Unsafe run directory')
    path = folder / (datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-') + secrets.token_hex(6) + '.log')
    path.touch(mode=0o600, exist_ok=False)
    path.write_text('\n'.join(rows) + '\n', encoding='ascii')
    print('Run log', path)
    return path


def browse(app, latest=False):
    folder = run_folder(app)
    entries = ui.ordered([(app.slug, path) for path in folder.iterdir()
                          if re.fullmatch(r'[0-9]{8}-[0-9]{6}-[0-9a-f]{12}\.log', path.name)
                          and not path.is_symlink() and path.is_file()]) if ui.private(folder) else []
    if not entries:
        print('No runs yet. Choose G to review a check.')
        return
    selected = entries[0]
    if not latest:
        if ui.VT:
            with ui.screen():
                selected = ui.picker(entries, selected, ui.key, 'Run history')
            if not selected:
                return
        else:
            for number, (_, path) in enumerate(entries, 1):
                print(number, path.name)
            choice = app.ask('Run number or Enter to return')
            if not choice.isdecimal() or len(choice) > 9 or not 1 <= int(choice) <= len(entries):
                return
            selected = entries[int(choice)-1]
    if ui.VT:
        import skill_ai
        with ui.screen():
            while selected:
                _, path = selected
                lines = ui.read_log(path)

                def ask(cursor):
                    skill_ai.log_session(app.slug, path, lines, cursor)

                command = ui.reader(f'{app.slug} / {path.name}', lines, ui.key, True,
                                    assistant=ask, path=path)
                if command == 'F':
                    selected = ui.picker(entries, selected, ui.key, 'Run history') or selected
                elif command != 'U':
                    break
    else:
        lines = ui.read_log(selected[1])
        print(selected[1], *lines, sep='\n')
        ui.plain_log_ai(app.slug,selected[1],lines)


def handle(app, action, review, check):
    """Only a fresh, explicit Run invokes the read-only adapter."""
    if action not in {key for key, _, _ in ACTIONS}:
        return False
    try:
        if action == 'G':
            while True:
                choice = app.menu(review, [('B', '<', 'Back'), ('R', '>', 'Run check'),
                                           ('I', '#', 'Run history'), ('L', '?', 'Latest run log')])
                if choice == 'B':
                    break
                if choice == 'R':
                    check(app)
                else:
                    browse(app, choice == 'L')
        else:
            browse(app, action == 'L')
    except OSError:
        print('Check or history unavailable. Verify access before retrying.')
    return True
