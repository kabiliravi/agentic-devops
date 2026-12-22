"""Catalog entry. The original native launchers remain Python-free."""
import os
from pathlib import Path
import subprocess
import platform

from runtime import UI, Jump
from target import remote, HOST

HERE = Path(__file__).resolve().parent


def local():
    args = ['cmd.exe', '/d', '/c', 'local.cmd'] if os.name == 'nt' else ['sh', 'unix.sh', 'local']
    if subprocess.run(args, cwd=HERE).returncode:
        print('Check installation state and privileges before retrying.')


def main():
    ui = UI('python')
    hint = os.getenv('SKILL_JENKINS_HOST', '')
    if not HOST.fullmatch(hint):
        hint = ''
    while True:
        try:
            if hint:
                print('Jenkins URL host:',hint,'| Verify the actual executor.')
            action = ui.menu('Python / Select target',
                             [('S','>', 'SSH Linux / Windows'),('L','>', 'This machine '+platform.node())],root=True)
            if action == 'S':
                ui.event('ssh_setup')
                remote(HERE.parent,hint)
            elif action == 'L':
                if hint and ui.ask('Type LOCAL to confirm this is the Jenkins target') != 'LOCAL':
                    continue
                ui.event('local_setup')
                local()
            return
        except Jump:
            continue
        except (ValueError, OSError, subprocess.SubprocessError):
            ui.event('failed')
            print('Check host trust, login, privileges and installation status before retrying.')


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print('Session stopped. Check any pending changes.')
