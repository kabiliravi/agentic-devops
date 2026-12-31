"""Interactive skill catalog. Only run trusted launchers from this checkout."""
import os
from pathlib import Path
import re
import subprocess
import sys
import skill_ui as ui

ROOT = Path(__file__).resolve().parents[1]
KEYS = 'ABCDEFGHIJKLMNOPQRSTUVWY'


def catalog(root=ROOT):
    return sorted(p.parent for p in root.rglob('SKILL.md')
                  if p.is_file() and p.resolve() == p and not any(part.startswith('.') for part in p.relative_to(root).parts)
                  and re.fullmatch('[a-z0-9-]+', p.parent.name))


GIT_SKILLS = ('github', 'git-operations', 'bitbucket')


def git_entry(folder):
    return (folder.name == 'github' and folder.parent.name == 'cicd'
            and (folder/'scripts/provider_menu.py').is_file()
            and (folder/'scripts/github_tools.py').is_file())


def display_name(folder):
    return 'git' if git_entry(folder) else folder.name


def menu_items(leaves):
    """Group the Git launchers without hiding standalone exports or their logs."""
    grouped = {p.parent for p in leaves if git_entry(p)}
    return [p for p in leaves if p.parent not in grouped or p.name not in GIT_SKILLS[1:]]


def command(folder):
    for script in ('scripts/cli.py', 'scripts/workflow.py', 'scripts/create.py'):
        if (folder/script).is_file() and (folder/script).resolve() == folder/script:
            return [sys.executable, '-B', script]
    launcher = 'start.bat' if os.name == 'nt' else 'start.sh'
    if (folder/launcher).is_file() and (folder/launcher).resolve() == folder/launcher:
        return ['cmd.exe', '/d', '/c', 'start.bat'] if os.name == 'nt' else ['sh', 'start.sh']


def open_skill(folder):
    args = command(folder)
    if args:
        print('Opening', display_name(folder), '| Exit the child menu to return.', flush=True)
        if folder.name == 'jenkins' and sys.version_info < (3, 11):
            print('Jenkins requires Python 3.11+. Reopen the catalog with that interpreter.')
            return
        result = subprocess.run(args, cwd=folder, env=dict(os.environ, SKILL_RETURN_TO='skills'))
        if result.returncode:
            print('Child exited with status', result.returncode)
        return
    data = (folder/'SKILL.md').read_text('utf-8-sig')
    lines = [re.sub('[^ -~]', '?', line.expandtabs(4)) for line in data.splitlines()]
    if ui.VT:
        with ui.screen():
            ui.reader(folder.name + ' / SKILL.md', lines or ['(empty)'], ui.key)
    else:
        print('\n'.join(lines))


def choose(items, cursor):
    width, height = ui.size()
    page = min(len(KEYS), height) if ui.VT else len(KEYS)
    start = cursor//page*page
    visible = items[start:start+page]
    rows = []
    for i, folder in enumerate(visible):
        kind = 'CLI  ' if command(folder) else 'Guide'
        group = folder.relative_to(ROOT).parts
        phase = group[0] if len(group) > 1 else ''
        if phase == '06-deployment-and-infrastructure':
            phase = '06-deployment'
        label = f'{kind}  {display_name(folder):<32} {phase}'
        mark = '>' if start+i == cursor else ' '
        rows.append(mark + ui.paint(f'[{KEYS[i]}]', '30;106') + ' ' +
                    ui.paint(label[:width-5].ljust(width-5), '97;44' if mark == '>' else '0'))
    if ui.VT:
        ui.frame(f'Skills / {len(items)}', rows, '? Help  |  Up/Down  PgUp/PgDn  |  Letter or Enter',
                 ['Enter Open','! Guide', '@ AI help', 'Z Logs','X Exit'], cursor, len(items))
        answer = ui.key().upper()
    else:
        print(f'Skills / {len(items)}', *rows, '[!] Guide  [@] AI help  [Z] Logs  [X] Exit  PGUP/PGDN pages', sep='\n', flush=True)
        # Leave following input for a launched child process.
        raw = bytearray()
        while True:
            char = os.read(sys.stdin.fileno(), 1)
            if not char:
                raise EOFError
            if char == b'\n':
                break
            raw.extend(char)
        answer = raw.decode('ascii', 'ignore').strip().upper()
    if answer in ('X','BACK'):
        return cursor, 'exit'
    if answer == '?':
        selected = items[cursor]
        if isinstance(selected, Path):
            ui.show_help(display_name(selected), ui.help_text(selected/'README.md') or ui.help_text(selected/'SKILL.md'), inside=True)
        else:
            ui.show_help('Catalog', 'Enter opens the highlighted phase or linked catalog. X returns. Select a skill and press ? to read its guide.', inside=True)
        return cursor, None
    if answer == '!':
        return cursor, 'guide'
    if answer == '@':
        return cursor, 'ai'
    if answer in ('Z','LOG'):
        return cursor, 'logs'
    if answer == 'ENTER':
        return cursor, 'open'
    if answer and answer in KEYS[:len(visible)] and len(answer) == 1:
        return start + KEYS.index(answer), 'open'
    return ui.move(answer, cursor, page, len(items)), None


def walkthrough(folder):
    """Track operator-reviewed steps in memory. Never interpret guide text as commands."""
    guide = folder / 'README.md'
    if not guide.is_file() or guide.resolve() != guide:
        print('No local walkthrough available.')
        return
    section = guide.read_text('utf8').partition('## Walk through the task')[2].split('\n## ', 1)[0]
    steps = re.findall(r'^\d+\. (.+)$', section, re.M)
    if not steps:
        print('No numbered steps. Open the skill guide for instructions.')
        return
    index = reviewed = 0
    while True:
        step = ''.join(ch for ch in steps[index] if ch.isprintable())
        print(f'\n{display_name(folder)} | {index+1}/{len(steps)} | {reviewed} reviewed')
        print(step)
        rows = [('O', '>', 'Open skill and return here on exit'),
                ('A', '?', 'Ask AI about this step'), ('Z', '>', 'Read session logs')]
        if index:
            rows.append(('P', '<', 'Previous step'))
        if index < reviewed and index+1 < len(steps):
            rows.append(('N', '>', 'Next unlocked step'))
        elif index == reviewed:
            rows.append(('D', '>', 'Mark reviewed and advance'))
        rows.append(('X', '<', 'Return to catalog'))
        if ui.TTY:
            action = ui.menu_key('Developer walkthrough', rows, ui.key, folder=folder)
        else:
            for key, _, label in rows:
                print(f'[{key}] {label}')
            action = ui.key().upper()
        if action in ('BACK', 'MAIN', 'X'):
            return
        if action == 'O':
            open_skill(folder)
        elif action in ('A', '@'):
            from skill_ai import help_session
            help_session(folder.name, folder, evidence=f'Guide step {index+1}: {step}')
        elif action in ('Z', 'LOG'):
            ui.view_logs([folder.name])
        elif action == 'P' and index:
            index -= 1
        elif action == 'N' and index < reviewed and index+1 < len(steps):
            index += 1
        elif action == 'D' and index == reviewed:
            reviewed += 1
            index = min(reviewed, len(steps)-1)
            if reviewed == len(steps):
                print('Walkthrough reviewed. Verify operational results separately.')


def main():
    state = ui.Defaults('devops-catalog')
    cursor = None
    while True:
        leaves = catalog()
        items = menu_items(leaves)
        if not items:
            print('No skills found.')
            return
        if cursor is None:
            saved = state.data.get('skill')
            cursor = next((i for i,p in enumerate(items) if display_name(p)==saved
                           or (git_entry(p) and saved in GIT_SKILLS)), 0)
        cursor = min(cursor, len(items)-1)
        try:
            with ui.screen():
                action = None
                while not action:
                    cursor, action = choose(items, cursor)
            if action == 'exit':
                return
            if action == 'guide':
                walkthrough(items[cursor])
            elif action == 'ai':
                from skill_ai import help_session
                help_session(items[cursor].name, items[cursor])
            elif action == 'logs':
                ui.view_logs([p.name for p in leaves])
            else:
                state.remember('skill', display_name(items[cursor]))
                open_skill(items[cursor])
        except (ui.Jump, KeyboardInterrupt):
            continue
        except OSError as error:
            print('Unable to open selection.', error.strerror)


if __name__ == '__main__':
    try:
        main()
    except EOFError:
        pass
