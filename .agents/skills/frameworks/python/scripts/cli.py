"""Catalog entry. The original native launchers remain Python-free."""
import os
from pathlib import Path
import subprocess

import runtime  # Prefer the checkout runtime when available.
from target import select_target

HERE = Path(__file__).resolve().parent


def local():
    args = ['cmd.exe', '/d', '/c', 'local.cmd'] if os.name == 'nt' else ['sh', 'unix.sh', 'local']
    if subprocess.run(args, cwd=HERE).returncode:
        print('Check installation state and privileges before retrying.')


def main():
    select_target(__file__, local)


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print('Session stopped. Check any pending changes.')
