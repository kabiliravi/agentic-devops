# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Initialize an exported product without committing or overwriting planning files."""
import os
from pathlib import Path
import subprocess

PRIVATE = ('product.json','MVP.md','REVIEW.md','backlog.csv','providers.csv',
           'comparison.md','inputs','outputs','.env','.env.*')


def check(ok, message):
    if not ok:
        raise ValueError(message)


def git(root, *args):
    env = {k:v for k,v in os.environ.items() if k not in
           ('GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_COMMON_DIR','GIT_OBJECT_DIRECTORY')}
    env['GIT_TERMINAL_PROMPT'] = '0'
    result = subprocess.run(['git','-C',str(root),*args], capture_output=True,
                            text=True,encoding='utf8',errors='replace',env=env,timeout=90)
    if result.returncode and args[0]=='var':
        raise ValueError('Configure your Git user.name and user.email before committing, then retry W.')
    if result.returncode and args[0]=='push':
        raise ValueError('Push failed. Check credentials, workflow scope and branch protection. Use T to verify or retry the local commit.')
    check(result.returncode==0, 'Git '+args[0]+' failed. Check git status, origin and GitHub credentials (gh auth setup-git). No reset was attempted.')
    return result.stdout.rstrip('\r\n')


def destination(path, product):
    path = Path(path).expanduser().absolute()
    check(path.name=='product.json' and path.is_file() and path.resolve()==path,
          'Select a regular product.json in a trusted local export.')
    root = path.parent
    check(root.name==product and not any((parent/'.git').exists() for parent in root.parents),
          'Choose the matching product directory outside another checkout.')
    meta = root/'.git'
    check(not meta.is_symlink() and meta.resolve()==meta and (not meta.exists() or meta.is_dir()),
          'Linked Git metadata or worktree detected. Inspect it separately.')
    if meta.exists():
        check(Path(git(root,'rev-parse','--show-toplevel')).resolve()==root,
              'Git root differs from the product directory.')
    return root


def initialize(root):
    if not (root/'.git').exists():
        git(root,'init','-b','main')
    check(Path(git(root,'rev-parse','--show-toplevel')).resolve()==root,'Review the Git working tree.')
    exclude = root/'.git/info/exclude'
    check(exclude.resolve()==exclude and not exclude.is_symlink(),'Check local exclude file.')
    exclude.parent.mkdir(exist_ok=True)
    old = exclude.read_text('utf8') if exclude.exists() else ''
    additions = ['/'+name for name in PRIVATE if '/'+name not in old.splitlines()]
    if additions:
        with exclude.open('a',encoding='utf8',newline='\n') as stream:
            stream.write('\n# Local product planning files\n'+'\n'.join(additions)+'\n')
    git(root,'check-ignore','-q','product.json')
    print('Local Git initialized and verified. Drafts excluded locally. No files staged or pushed.')


def attach(root, url, branch):
    check(branch and not branch.startswith('-'),'Check the remote default branch.')
    git(root,'check-ref-format','--branch',branch)
    if 'origin' in git(root,'remote').splitlines():
        check(git(root,'remote','get-url','--all','origin')==url and
              git(root,'remote','get-url','--push','--all','origin')==url,
              'Existing origin differs. No remote was replaced.')
    else:
        git(root,'remote','add','origin',url)
    check(git(root,'remote','get-url','origin')==url,'Unexpected origin rewrite.')
    ref = 'refs/remotes/origin/'+branch
    git(root,'fetch','--no-tags','origin','refs/heads/'+branch+':'+ref)
    target = git(root,'rev-parse','--verify',ref)
    heads = git(root,'for-each-ref','--format=%(refname)','refs/heads')
    if heads:
        check(git(root,'rev-parse','HEAD')==target and
              git(root,'rev-parse','--symbolic-full-name','@{upstream}')==ref,
              'Local history or upstream differs. Review git status and git log. No merge or reset performed.')
    else:
        check(not git(root,'ls-files','--stage'),'Local index has staged files. Review them first.')
        local = {f.name.casefold() for f in root.iterdir()}
        remote = git(root,'ls-tree','-z','--name-only',target).split('\0')
        check(not any(n.casefold() in local for n in remote),'Remote files overlap local files. Resolve separately. No files overwritten.')
        git(root,'checkout','--no-overwrite-ignore','-b',branch,'--track','origin/'+branch)
    check(git(root,'rev-parse','HEAD')==target and
          git(root,'rev-parse','--symbolic-full-name','@{upstream}')==ref,'Verify the checked out revision.')
    print('Verified',url,branch,target[:12])
    print(git(root,'status','-sb'))


def setup(ui, path, plan, remote=None):
    root = destination(path,plan['product'])
    print('Local folder',root,'| keep drafts private via .git/info/exclude. No upload.')
    if remote:
        url = 'https://github.com/'+plan['owner']+'/'+plan['product']+'.git'
        print('Connect to',url,'and check out',remote['default_branch'])
    phrase = ('LINK ' if remote else 'INIT ')+plan['product']
    if ui.ask('Type '+phrase+' to continue')!=phrase:
        return
    initialize(root)
    if remote:
        attach(root,url,remote['default_branch'])
    return root
