# SPDX-License-Identifier: GPL-3.0-only
"""Diagnose Git and verify writes in a disposable checkout, never in the developer's index."""
import argparse
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory

import git_ops
import git_credentials
import run_history


def diagnose(root):
    root = Path(root).resolve()
    if not (root/'.git').exists():
        raise ValueError('Choose the root of a Git checkout.')
    print('Checkout:', root)
    for args in (['status','--short','--branch'], ['diff','--stat'], ['diff','--cached','--stat']):
        git_ops.show('Read-only checkout check',['git',*args])
        print(git_ops.read(['git','--no-optional-locks',*args],root) or '(none)')
    lock = root/git_ops.read(['git','rev-parse','--git-path','index.lock'],root)
    print('Index lock:', 'present. Check active Git processes. Never delete automatically.'
          if lock.exists() else 'absent')
    print('Index directory:', 'writable according to OS' if os.access(lock.parent,os.W_OK) else 'check permissions')
    for role in ('AUTHOR','COMMITTER'):
        result = git_ops.call(['git','var','GIT_'+role+'_IDENT'],root)
        print(role, 'configured' if not result.returncode else 'check user.name and user.email')
    print('Unresolved conflicts:', 'yes' if git_ops.read(['git','ls-files','-u'],root) else 'none')
    print('Origin:',git_ops.origin(root))


def verify(root, remote=False, ui=None):
    """A real clone or a throwaway local receiver, with no access to the caller's staged changes."""
    branch = 'test/git-operations-'+secrets.token_hex(5)
    ref = 'refs/heads/'+branch
    url = ''
    if remote:
        url = git_ops.origin(root)
        if git_ops.origin(root,True)!=url or git_ops.endpoint(url).scheme=='git':
            raise ValueError('Use a matching HTTPS or SSH fetch and push origin.')
        print('Clone the remote default branch and publish one test commit to',url,ref)
        print('This may trigger CI. The remote branch remains for review.')
        if input('Type PUBLISH to run this remote test: ')!='PUBLISH':
            print('Cancelled before cloning.')
            return False

    with TemporaryDirectory(prefix='git-operations-check-') as tmp:
        base = Path(tmp)
        work = base/'checkout'
        receiver = base/'receiver.git'
        def step(name, *args, cwd=None, network=False):
            cmd = ['git',*args]
            if remote and network:
                cmd = git_credentials.git_command([*git_ops.GIT,*args],url)
            print('Check:',name,flush=True)
            if not remote and network:
                # file transport is limited to this test's new local bare repository.
                result = subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=60,
                    env=dict(os.environ,GIT_ALLOW_PROTOCOL='file',GIT_TERMINAL_PROMPT='0',
                             GIT_DIR=str(work/'.git'),GIT_WORK_TREE=str(work)))
            else:
                result = git_ops.call(cmd,cwd or work)
            if ui:
                run_history.step(ui,name,result.returncode,False)
            if result.returncode:
                code = git_ops.failure_code(result.stderr)
                if ui:
                    run_history.reason(ui,code)
                print(name,'FAILED | exit',result.returncode,run_history.REASONS[code])
                raise ValueError('Verification stopped at '+name)
            return result.stdout.strip()

        if remote:
            step('clone','clone','--depth=1','--no-tags','--single-branch','--',url,str(work),
                 cwd=base,network=True)
        else:
            step('receiver','init','--bare','-q',str(receiver),cwd=base)
            step('checkout','init','-q',str(work),cwd=base)
            step('remote','remote','add','origin',str(receiver))
        step('branch','switch','-c',branch)
        name = 'git-operations-check-'+secrets.token_hex(5)+'.txt'
        with (work/name).open('x',encoding='ascii') as out:
            out.write('Git operations verification\n')
        step('stage','--literal-pathspecs','add','--',name)
        if step('index','diff','--cached','--name-only')!=name:
            raise ValueError('Unexpected files in the test index.')
        identity = [] if remote else ['-c','user.name=Git Check','-c','user.email=check@example.invalid']
        step('commit',*identity,'commit','-m','test: verify Git operations')
        sha = step('head','rev-parse','HEAD')
        if step('files','diff-tree','--root','--no-commit-id','--name-only','-r','HEAD')!=name:
            raise ValueError('Unexpected test commit content. Push stopped.')
        push = ['-c','push.followTags=false','push']
        step('dry-run',*push,'--dry-run','origin','HEAD:'+ref,network=True)
        print('Test commit:',sha,'| Branch:',ref)
        if ui and remote:
            ui.remember('pending',['test-push',url,ref,sha])
        step('push',*push,'origin','HEAD:'+ref,network=True)
        result = step('verify','ls-remote','--refs','origin',ref,network=True)
        if result.split()!=[sha,ref]:
            raise ValueError('Receiver SHA does not match. Check the test branch.')
        if ui and remote:
            ui.remember('pending',False)
        print('VERIFIED', 'remote' if remote else 'temporary local receiver',ref,sha)
        return True


def menu(ui, folder):
    from runtime import Jump
    key = ui.menu('Git diagnosis and write tests',[
        ('D','?','Inspect checkout, index lock, identity and conflicts'),
        ('L','>','Test stage, commit and push to a temporary local receiver'),
        ('R','>','Publish a new test branch from an isolated remote clone'),
        ('B','<','Back')])
    if key=='B':
        return
    with run_history.operation(ui,{'D':'diagnose','L':'local-test','R':'remote-test'}[key]):
        if key=='D':
            diagnose(folder)
            return
        if key=='R':
            git_ops.check_pending(ui)
            print('Use Q first if a previous remote test was interrupted.')
        if not verify(folder,key=='R',ui):
            raise Jump('BACK')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path.cwd())
    tests = parser.add_mutually_exclusive_group()
    tests.add_argument('--local-test',action='store_true')
    tests.add_argument('--remote-test',action='store_true')
    options = parser.parse_args()
    try:
        if options.local_test or options.remote_test:
            if not verify(options.repo.resolve(),options.remote_test):
                raise SystemExit(2)
        else:
            diagnose(options.repo)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(exc if isinstance(exc,ValueError) else 'Git or filesystem access failed. Check prerequisites.')
        raise SystemExit(1)
