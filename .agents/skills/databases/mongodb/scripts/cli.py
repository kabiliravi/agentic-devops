"""Database client and reviewed server setup on the selected host."""
from preflight import discover, versions
from pathlib import Path
import subprocess
import shutil
import sys
import run_history
from runtime import UI, Jump, open_setup, ui as terminal

NAME = Path(__file__).resolve().parents[1].name
SETUP = {'Y':'python'}


def check(ui):
    missing = discover()
    if NAME=='mongodb':
        from preflight import inspect_host
        state = inspect_host()
        run_history.record(ui, 'mongodb', [('ping', 'passed' if state[4] else 'failed')])
    else:
        checks = [(name,'found' if shutil.which(name) else 'missing')
                  for name in ('mysql','mysqld','mysqldump')]
        run_history.record(ui, 'mysql', checks)
        print('Native binaries are optional for browsing. Use D for the Python driver.')
    return missing


def local_browser(action="B"):
    from db_client import dispatch
    try:
        dispatch(UI(NAME), NAME, action)
    except Jump:
        return


def main():
    ui = UI(NAME)
    ui.custom_history = True
    while True:
        try:
            title = 'MongoDB' if NAME=='mongodb' else 'MySQL'
            actions = [('B','>','Connect and browse databases | data, editor and administration'),
                       ('U','>','Users and roles | check or repair restore permissions'),
                       ('K','>','Connection explorer | saved connection strings'),
                       ('D','+','Check or install client driver'),
                       ('M','+',title+' setup and authentication wizard | native, Docker, Kubernetes and services'),
                       ('H','?','Check host and prerequisites'),('C','?','Check versions on trusted PATH'),
                       ('P','>','Review plan')]
            actions.insert(1,('T','?','Troubleshoot MongoDB | DNS, TCP, TLS and ping without a password'))
            actions.insert(1,('S','?','MongoDB status | change port, listener, ping and paths'))
            actions.extend(run_history.ACTIONS)
            actions.extend((key, '>', name + ' setup via SSH or locally') for key, name in SETUP.items())
            action = ui.workflow(NAME, actions, transient=('B','K','D','M','S','T','U'))
            if run_history.handle(ui, action, 'Review host prerequisites and installed tools', check):
                continue
            if action in SETUP:
                open_setup(SETUP[action])
                continue
            if action == 'S':
                from mongo_storage import status_screen
                status_screen(ui)
                continue
            if action == 'C':
                versions()
                ui.event('version_check')
                if terminal.VT:
                    input('Press Enter to return > ')
                continue
            if action in ('B','K','D','M','T','U'):
                import db_client
                db_client.dispatch(ui,NAME,action)
                continue
            missing = check(ui) if action == 'H' else []
            if action == 'H' and terminal.VT:
                input('Press Enter to return > ')
            if missing and action == "H":
                print('Review the plan and host role before installing missing tools.')
                continue
            if action == 'P':
                print((Path(__file__).resolve().parents[1] / 'references/plan.md').read_text('utf8'))
                ui.menu('Read-only review', [('B','↩','Return to actions')])
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            print(error)
            if terminal.VT:
                input('Press Enter to return > ')
        except Jump:
            continue


if __name__ == '__main__':
    try:
        from target import select_target
        # The remote Python runtime is already executing this menu.
        if sys.argv[1:] == ['--on-target']:
            SETUP.clear()
        select_target(__file__, main, SETUP, open_setup, browser=local_browser)
    except (KeyboardInterrupt, EOFError):
        print('\nStopped.')
