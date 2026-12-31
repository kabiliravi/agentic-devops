# SPDX-License-Identifier: GPL-3.0-only
"""Provider first, then choose a checkout, then operate on that exact selection."""
from pathlib import Path
import platform
import subprocess

import git_ops as git
import repo_browser as browser
import run_history
import provider_access
from forge_providers import PROVIDERS
from runtime import Jump, UI

from repository_history import OTHER, grid, provider_for

ROOT = [('1', '>', 'GitHub'), ('2', '>', 'GitLab'), ('3', '>', 'Bitbucket'),
        ('4', '>', OTHER + ' or self-hosted instance')]


def validate(url, name):
    actual = provider_for(url)
    if name != actual:
        raise ValueError(f'This remote belongs to {actual}. Choose that provider first.')


def existing(ui, name):
    suggested = ''
    if (Path.cwd()/'.git').exists():
        try:
            if provider_for(git.origin(Path.cwd())) == name:
                suggested = str(Path.cwd())
        except ValueError:
            pass
    path = git.destination(ui.ask('Absolute path to the existing repository', default=suggested))
    if not (path / '.git').exists():
        raise ValueError('Choose the checkout folder containing .git.')
    names = git.read(['git', 'remote'], path).splitlines()
    url = git.origin(path) if 'origin' in names else ui.ask('No origin. Enter the provider URL to add')
    if name:
        validate(url, name)
    browser.register(ui, path, url)


def history(ui, name):
    return grid(ui,name,manual=existing)


def repository(ui, name, native):
    url, folder = ui.data['repos'][0]
    validate(url, name)
    while True:
        rows = []
        if folder:
            rows += [('W','>','Working folder | view, edit and select changes'), ('S','?','Git status'), ('U','<','Pull fast-forward'),
                     ('D','+','Stage path'), ('M','#','Commit staged changes'),
                     ('P','>','Push branch'), ('E','>','Manage Git remotes'),
                     ('J','>','Browse local commits'),
                     ('Y','?','Diagnose Git and test stage, commit and push')]
        else:
            rows.append(('C','+','Clone or match this URL to a local checkout'))
        rows += [('O','>','Browse remote snapshot'), ('K','*','Sign-in and troubleshooting')]
        if name == 'GitHub':
            rows.append(('A','>','GitHub Actions'))
        if native and name in ('GitHub','GitLab','Bitbucket'):
            rows.append(('T','>',name+' tools'))
        rows += [('I','#','Run history'), ('L','?','Latest run log'),
                 ('Q','?','Review pending change'), ('B','<','Choose another repository')]
        result = vars(ui).get('last_git_result','')
        title = (result+' | L log | ' if result else '')+name+' / '+url+' | '+(folder or 'URL only')
        if ui.data.get('pending'):
            title = 'Q pending | '+title
        try:
            key = ui.menu(title, rows)
            if key == 'B':
                return
            if key == 'C':
                browser.checkout(ui, url)
                url, folder = ui.data['repos'][0]
            elif key == 'W':
                from working_tree import browse
                browse(ui,folder)
            elif key == 'Y':
                from git_check import menu
                menu(ui,folder)
            elif key == 'K' and name != OTHER:
                url = provider_access.menu(ui,name,url,folder) or url
            elif key == 'T':
                native(name, folder)
            elif key in ('I','L'):
                run_history.handle(ui,key,'',None)
            else:
                git.dispatch(ui,key)
        except Jump as jump:
            if jump.args != ('BACK',):
                raise
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            failure(error)


def failure(error):
    if isinstance(error, ValueError):
        print(error)
    else:
        print('Check access to the checkout, Git executable and selected service.')


def intent(ui, provider, native):
    name = provider.name if provider else OTHER
    while True:
        rows = [('C','+','Clone a repository from a URL'),
                ('L','>','Already cloned | choose a local checkout'),
                ('H','#','Repository history | import or remove entries')]
        if provider:
            rows.append(('K','*','Sign-in and troubleshooting'))
            rows.append(('W','>','Browse workspaces and repositories'))
        rows.append(('O','>','Open a remote URL without cloning'))
        if native and name in ('GitHub','GitLab','Bitbucket'):
            rows.append(('T','>',name+' tools'))
        rows += [('Q','?','Review pending change'), ('B','<','Change provider')]
        try:
            ui.last_git_result = ''
            action = ui.menu(name+' / Choose a repository', rows)
            if action == 'B':
                return
            if action == 'K':
                provider_access.menu(ui,name)
                continue
            if action == 'T':
                native(name, '')
                continue
            if action == 'Q':
                git.dispatch(ui,'Q')
                continue
            selected = name
            if action in ('C','O'):
                url = ui.ask(name+' repository URL without credentials')
                if not url:
                    continue
                validate(url, name)
                if action == 'C':
                    browser.checkout(ui, url)
                else:
                    git.remember(ui,url)
            elif action == 'L':
                selected = grid(ui,name,local=True,manual=existing)
            elif action == 'H':
                selected = history(ui, name)
            elif action == 'W':
                if not browser.provider_browser(ui,provider()):
                    continue
            repository(ui,selected,native)
        except Jump as jump:
            if jump.args != ('BACK',):
                raise
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            failure(error)


def start(native=None, extra=None):
    ui = UI('git-operations')
    ui.custom_history = True
    while True:
        try:
            rows = [('L','>','Local checkouts | all Git providers'),
                    ('H','#','All saved repositories | include remote URLs')] + ROOT
            if extra:
                rows.append(('T','>','More Git tools and preferences'))
            key = ui.menu('Choose Git provider / '+platform.node(),rows,root=True)
            if key in ('L','H'):
                name = grid(ui,local=key=='L',manual=existing)
                repository(ui,name,native)
            elif key == 'T':
                extra()
                ui = UI('git-operations')
                ui.custom_history = True
            else:
                intent(ui, None if key=='4' else PROVIDERS[int(key)-1],native)
        except Jump:
            continue
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            failure(error)
        except (KeyError, TypeError, AttributeError):
            print('Unexpected response. Check the provider and access permissions.')
