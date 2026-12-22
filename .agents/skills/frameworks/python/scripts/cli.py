"""Catalog entry. The original native launchers remain Python-free."""
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
common = HERE.parents[2] / 'common'
if (common / 'target.py').is_file():
    sys.path.insert(0, str(common))
from target import select_target


def local():
    args = ['cmd.exe', '/d', '/c', 'local.cmd'] if os.name == 'nt' else ['sh', 'unix.sh', 'local']
    if subprocess.run(args, cwd=HERE).returncode:
        print('Check installation state and privileges before retrying.')


if __name__ == '__main__':
    try:
        select_target(__file__, local)
    except (KeyboardInterrupt, EOFError):
        print('Session stopped. Check any pending changes.')
