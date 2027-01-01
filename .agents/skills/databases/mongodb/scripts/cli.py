"""Inspect and set up MongoDB on the selected host."""
from preflight import inspect_host, setup, REQUIRED, discover, versions
from pathlib import Path
import subprocess
import sys
import run_history
from runtime import UI, Jump, open_setup, ui as terminal

NAME = Path(__file__).resolve().parents[1].name
SETUP = {key: skill for key, skill, tools in (
    ('D', 'docker-setup', {'docker'}),
    ('J', 'java', {'java', 'javac', 'jar'}),
    ('Y', 'python', {'python', 'python3', 'pip', 'pip3'}))
    if NAME != skill and tools.intersection(REQUIRED)}



def check(ui):
    missing = discover()
    state = inspect_host()
    run_history.record(ui, 'mongodb', [('ping', 'passed' if state[4] else 'failed')])
    return missing


def main():
    ui = UI(NAME)
    ui.custom_history = True
    while True:
        try:
            actions = [('M','+', 'MongoDB setup | inspect, then review changes'), ('H','🔍','Check host and prerequisites'), ('C','?', 'Check versions on trusted PATH'), ('P','📋','Review plan')]
            actions.extend(run_history.ACTIONS)
            actions.extend((key, '>', name + ' setup via SSH or locally') for key, name in SETUP.items())
            action = ui.workflow(NAME, actions, transient=('M',))
            if run_history.handle(ui, action, 'Inspect server version, service and ping loopback', check):
                continue
            if action in SETUP:
                open_setup(SETUP[action])
                continue
            if action == 'C':
                versions()
                ui.event('version_check')
                continue
            if action == 'M':
                setup(ui)
                if terminal.VT:
                    input('Press Enter to return to MongoDB > ')
                continue
            missing = check(ui) if action == 'H' else []
            if action == 'H' and terminal.VT:
                input('Press Enter to return to MongoDB > ')
            if missing and action == "H":
                print('Review the plan and host role before installing missing tools.')
                if 'docker' in missing and NAME != 'docker-setup':
                    print('Use D on the intended host to open Docker setup.')
                continue
            if action == 'P':
                print((Path(__file__).resolve().parents[1] / 'references/plan.md').read_text('utf8'))
                ui.menu('Read-only review', [('B','↩','Return to actions')])
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            print(error)
            if terminal.VT:
                input('Press Enter to return to MongoDB > ')
        except Jump:
            continue


if __name__ == '__main__':
    try:
        from target import select_target
        # The remote Python runtime is already executing this menu.
        if sys.argv[1:] == ['--on-target']:
            SETUP.clear()
        select_target(__file__, main, SETUP, open_setup)
    except (KeyboardInterrupt, EOFError):
        print('\nStopped.')
