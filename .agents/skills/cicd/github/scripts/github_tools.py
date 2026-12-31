# SPDX-License-Identifier: GPL-3.0-only
"""Expose provider-specific tools under the selected Git provider."""
from datetime import datetime, timezone
from pathlib import Path
import os
import platform
import sys
import subprocess

from operations import Problem, guide, export, versions
from runtime import UI, Jump, open_setup
from target import select_target
from preflight import REQUIRED, OPTIONAL, discover


def launch(entry, actions):
    folder = Path(entry).resolve().parents[1]
    def sibling(name, *args):
        script = folder.parent/name/'scripts/cli.py'
        if not script.is_file() or script.resolve() != script:
            print('This tool requires the full skills checkout on the selected host.')
            return
        result = subprocess.run([sys.executable, '-B', str(script), *args], cwd=script.parents[1],
                                env=dict(os.environ, SKILL_RETURN_TO='Git'))
        if result.returncode:
            print('Tool exited with status',result.returncode)

    def native(provider, checkout):
        if provider == 'Bitbucket':
            return sibling('bitbucket')
        ui = UI(folder.name)
        if checkout:
            ui.data['path:A:GitHub repository'] = checkout
        if provider == 'GitLab':
            try:
                lines = actions['L'][1](ui)
                if lines:
                    print(*lines, sep='\n')
            except Problem as error:
                print(error)
            return
        report = None
        while True:
            try:
                options = [('1','<','Back to repository selection')]
                options += [(k,'>',label) for k,(label,_) in actions.items() if k != 'L']
                options += [('D','>', 'Discover prerequisites'), ('C','>', 'Check versions on trusted PATH'),
                            ('P','>', 'Read workflow, verification and rollback')]
                if report:
                    options.append(('G','+', 'Save displayed summary to a new file'))
                options.append(('F','-', 'Forget last action and summary'))
                key = ui.workflow('GitHub tools / ' + (checkout or platform.node()), options, transient=('G','1','L'))
                if key == '1':
                    return
                if key == 'P':
                    report = None
                    guide(folder)
                    continue
                if key == 'F':
                    report = None
                    ui.remember('action','')
                    continue
                if key == 'D':
                    report = None
                    ui.prerequisites(REQUIRED, discover())
                    ui.event('discovery')
                    continue
                if key == 'G':
                    export(ui,report)
                    continue
                report = None
                if key == 'C':
                    label, lines = 'Tool versions', versions()
                else:
                    label, fn = actions[key]
                    print(label, '| Target host',platform.node())
                    lines = fn(ui)
                if lines:
                    print(*lines,sep='\n')
                    report = dict(skill=folder.name,action=label,summary=lines,
                                  checked_at=datetime.now(timezone.utc).isoformat())
                    ui.event('checked')
            except Jump:
                continue
            except (Problem, OSError, ValueError, KeyError, TypeError, AttributeError,
                    subprocess.SubprocessError, ArithmeticError) as exc:
                ui.event('failed')
                print(str(exc) if isinstance(exc,Problem) else
                      type(exc).__name__ + '. Check input, permissions and tool availability. Retry from the menu.')
    deps = {k:v for k,v,tool in [('D','docker-setup','docker'),('J','java','java'),('Y','python','python')]
            if tool in REQUIRED + OPTIONAL}
    try:
        from provider_menu import start
        def main():
            extra = None
            if (folder.parent/'git-operations/scripts/cli.py').is_file():
                extra = lambda: sibling('git-operations','--more-tools')
            start(native=native,extra=extra)
        select_target(entry,main,deps,open_setup)
    except (KeyboardInterrupt, EOFError):
        print('Stopped. Inspect any pending changes before retrying.')
