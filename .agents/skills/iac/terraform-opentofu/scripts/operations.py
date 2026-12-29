# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Interactive, read-only diagnostics and explicit export of reviewed summaries."""
import json
import os
import platform
import re
import shutil
import subprocess
import textwrap
from datetime import datetime, timezone
from pathlib import Path

from runtime import UI, Jump, open_setup, ui as console
from target import select_target
from preflight import REQUIRED, OPTIONAL, discover


class Problem(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Problem(message)


def field(ui, label, pattern=r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', default=''):
    key = 'input:' + str(ui.data.get('action')) + ':' + label
    saved = ui.data.get(key, default)
    value = ui.ask(label, default=saved if isinstance(saved, str) else default)
    if not value:
        raise Jump('BACK')
    require(re.fullmatch(pattern, value), 'Unexpected input. Check the format, then retry.')
    if label not in ('Short public purpose', 'Metadata path only (never enter secret values)'):
        ui.remember(key, value)
    return value


def location(ui, label='Project directory', file=False):
    key = 'path:' + str(ui.data.get('action')) + ':' + label
    value = ui.ask(label, default=ui.data.get(key, ''))
    if not value:
        raise Jump('BACK')
    p = Path(value.strip('"')).expanduser()
    require(p.is_absolute(), 'Enter an absolute path on this host.')
    p = p.resolve(strict=True)
    require(p.is_file() if file else p.is_dir(), 'Check the selected path.')
    ui.remember(key, str(p))
    return p


def read(path):
    require(path.resolve() == path and path.is_file() and not path.is_symlink(),
            'Select a regular file inside the reviewed project.')
    with path.open('rb') as stream:
        data = stream.read(16*1024*1024+1)
    require(len(data) <= 16*1024*1024, 'Use a smaller input (16 MiB limit).')
    return data.decode('utf-8-sig')


def document(ui, label):
    return read(location(ui, label, file=True))


def run(*args, allowed=(0,), timeout=40):
    exe = shutil.which(args[0])
    require(exe, 'Missing ' + args[0] + '. Check the trusted PATH on this host.')
    # All parameters are fixed flags, validated identifiers or paths to reviewed files.
    if exe.lower().endswith(('.cmd', '.bat')):
        require(all(re.fullmatch(r'[a-zA-Z0-9_./:=@-]+', a) for a in args[1:]),
                'Unsafe batch argument. Use a native executable.')
    result = subprocess.run([exe, *args[1:]], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=timeout, env=dict(os.environ, AWS_PAGER='', NO_COLOR='1'))
    require(result.returncode in allowed,
            f'{args[0]} exited with {result.returncode}. Verify the target, access, input and tool version.')
    return result.returncode, result.stdout.decode('utf8', 'replace').strip()


def output(*args):
    return run(*args)[1]


def data(*args):
    return json.loads(output(*args))


def count_rows(value):
    require(isinstance(value, list), 'Unexpected response. Check tool version and permissions.')
    return len(value)


def versions():
    result = []
    for tool in REQUIRED + OPTIONAL:
        if not shutil.which(tool):
            result.append(tool + ' absent from PATH')
            continue
        flags = {'aws':['--version'], 'kubectl':['version','--client'],
                 'helm':['version','--short'], 'docker':['--version'], 'terraform':['version'],
                 'tofu':['version'], 'vault':['version'], 'java':['--version'],
                 'php-cgi':['-v'], 'az':['version','--output','json']}
        try:
            value = output(tool,*flags.get(tool,['--version']))
            match = re.search(r'\b\d+\.\d+(?:\.\d+){0,2}\b', value)
            result.append(tool + ' ' + (match[0] if match else 'version unknown'))
        except (Problem, OSError, subprocess.SubprocessError):
            result.append(tool + ' version unavailable')
    return result


def guide(folder):
    path = folder/'SKILL.md'
    lines = read(path if path.exists() else folder/'references/plan.md').splitlines()
    if console.VT:
        with console.screen():
            console.reader(folder.name, [part for line in lines
                           for part in (textwrap.wrap(line, console.size()[0]) or [''])], console.key)
    else:
        print('\n'.join(lines))


def export(ui, report):
    directory = location(ui, 'Existing directory for a new JSON report')
    dest = directory / (report['skill'] + '-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.json')
    print('Save the displayed summary only:', dest)
    if ui.ask('Type SAVE or Enter to cancel') != 'SAVE':
        print('Cancelled.')
        return
    content = json.dumps(report,indent=2) + '\n'
    ui.event('save_pending')
    with os.fdopen(os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w',encoding='utf8') as stream:
        stream.write(content)
    require(dest.read_text('utf8') == content, 'Could not verify report. Inspect the file before retrying.')
    ui.event('saved')
    print('Report verified.')


def launch(entry, actions):
    folder = Path(entry).resolve().parents[1]
    def main():
        ui = UI(folder.name)
        report = None
        while True:
            try:
                options = [(k,'>',label) for k,(label,_) in actions.items()]
                options += [('D','>', 'Discover prerequisites'), ('C','>', 'Check versions on trusted PATH'),
                            ('P','>', 'Read workflow, verification and rollback')]
                if report:
                    options.append(('G','+', 'Save displayed summary to a new file'))
                options.append(('F','-', 'Forget last action and summary'))
                key = ui.workflow(folder.name + ' / ' + platform.node(), options, transient=('G',))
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
        select_target(entry,main,deps,open_setup)
    except (KeyboardInterrupt, EOFError):
        print('Stopped. Inspect any pending changes before retrying.')
