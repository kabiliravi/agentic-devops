# SPDX-License-Identifier: GPL-3.0-or-later
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

from pathlib import Path
import re
import sys


def first(ui):
    base = location(ui,'GitHub repository')/'.github/workflows'
    files = sorted([*base.glob('*.yml'),*base.glob('*.yaml')])
    require(files,'No workflow files found in .github/workflows.')
    texts = [read(p) for p in files]
    uses = re.findall(r'(?m)^\s*-?\s*uses:\s*([^\s#]+)', '\n'.join(texts))
    floating = sum('@' in v and not re.search(r'@[a-fA-F0-9]{40}$',v) for v in uses)
    return [f'Workflows: {len(files)}', f'Action references to review for immutable pins: {floating}',
            'Files mentioning pull_request_target: '+str(sum('pull_request_target' in t for t in texts)),
            'Files without an explicit permissions key: '+str(sum('permissions:' not in t for t in texts)),
            'Text checks only. Review reusable workflows separately.']


def second(ui):
    helper = str(Path(__file__).with_name('scaffold_repo.py'))
    print(output(sys.executable,'-B',helper,'--list'))
    owner = field(ui,'Owner',r'[a-zA-Z0-9][a-zA-Z0-9-]*')
    name = field(ui,'Repository slug',r'[a-z][a-z0-9-]{0,62}')
    kind = field(ui,'Archetype',default='generic')
    purpose = field(ui,'Short public purpose',r'[a-zA-Z0-9][a-zA-Z0-9 ,.-]{0,160}')
    args = [sys.executable,'-B',helper,'--name',name,'--owner',owner,'--purpose',purpose,'--archetype',kind]
    print(output(*args,'--dry-run'))
    parent = location(ui,'Parent directory for optional creation (Enter cancels)')
    dest = parent/name
    require(not dest.exists() and not dest.is_symlink(),'Choose a new destination.')
    print('Create a local scaffold only:',dest)
    if ui.ask('Type CREATE or Enter to cancel') != 'CREATE':
        return ['Preview only. No files written.']
    ui.event('create_pending')
    dest.mkdir()
    output(*args,'--out',str(dest))
    require((dest/'README.md').is_file(),'Inspect the incomplete scaffold before retrying.')
    ui.event('created')
    return ['Local README verified. No remote repository created.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Review workflow permissions and triggers', first), 'B': ('Preview a local repository scaffold', second)})
