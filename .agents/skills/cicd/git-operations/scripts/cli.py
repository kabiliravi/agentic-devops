# SPDX-License-Identifier: GPL-3.0-only
"""Interactive Git operations on the selected machine."""
from pathlib import Path
import subprocess
import sys

import run_history
from runtime import UI, Jump
from preflight import REQUIRED, discover, versions
from git_ops import dispatch

NAME = 'git-operations'
SETUP = {}
ACTIONS = [('W','>','Browse workspaces or clone'), ('N','+','Select repository'),
           ('E','>','Manage Git remotes'), ('J','>','Browse local commits'),
           ('O','>','Browse remote snapshot'), ('S','?','Git status'), ('C','+','Clone'),
           ('U','<','Pull fast-forward'), ('D','+','Stage path'), ('M','#','Commit staged changes'),
           ('P','>','Push branch'), ('A','>','GitHub Actions'), ('K','*','Credential setup'),
           ('Q','?','Review pending change'), ('H','?','Check prerequisites'),
           ('T','?','Tool versions'), ('B','?','Read guide'), *run_history.ACTIONS]


def check(ui):
    missing = discover()
    run_history.record(ui, 'prerequisites', [
        (tool, 'missing' if tool in missing else 'found') for tool in REQUIRED])
    return missing


def more_tools():
    ui = UI(NAME)
    ui.custom_history = True
    while True:
        try:
            current = ui.data.get('repos') or [['Select a repository with N','']]
            title = 'Git / ' + '  '.join(current[0])
            if ui.data.get('pending'):
                title += ' | Q: review pending operation'
            key = ui.workflow(title, [('1','<','Return to provider selection'), *ACTIONS], transient=tuple('CUDMPAKQWE'))
            if key == '1':
                return
            if run_history.handle(ui, key, 'Review installed tools on this host', check):
                continue
            if key == 'H':
                check(ui)
            elif key == 'T':
                versions()
            elif key == 'B':
                print((Path(__file__).resolve().parents[1]/'README.md').read_text('utf8'))
            else:
                dispatch(ui,key)
        except Jump:
            continue
        except subprocess.TimeoutExpired:
            print('Command timed out. Check local and remote state before retrying.')
        except (KeyError, TypeError, AttributeError):
            print('Unexpected provider response. Check the workspace and API permissions.')
        except OSError:
            print('Check Git, gh, filesystem access and local credential tools.')
        except ValueError as error:
            print(error)


def main():
    from provider_menu import start
    start(extra=more_tools)


if __name__ == '__main__':
    try:
        from target import select_target
        if sys.argv[1:] == ['--more-tools']:
            more_tools()
        else:
            select_target(__file__, main, SETUP, None)
    except (KeyboardInterrupt, EOFError):
        print('Stopped. Review any pending operation before retrying.')
