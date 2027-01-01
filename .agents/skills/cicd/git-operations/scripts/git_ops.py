# SPDX-License-Identifier: GPL-3.0-only
"""Git and GitHub CLI operations on one reviewed repository at a time."""
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import subprocess
import sys
from urllib.parse import urlsplit

import run_history
import git_credentials
from runtime import Jump

# Reset inherited helper lists to avoid invoking plaintext credential stores.
HELPER = 'wincred' if os.name == 'nt' else 'osxkeychain' if sys.platform == 'darwin' else 'libsecret'
GIT = ['git', '-c', 'credential.helper=', '-c', 'credential.helper=' + HELPER,
       '-c', 'credential.useHttpPath=true', '-c', 'http.followRedirects=false']


def endpoint(url):
    if not url or url.strip()!=url or not url.isascii() or not url.isprintable() or len(url) > 600:
        raise ValueError('Enter a clean repository URL.')
    if re.fullmatch(r'[\w.-]+@[\w.-]+:[\w./-]+', url):
        url = 'ssh://' + url.replace(':', '/', 1)
    u = urlsplit(url)
    if (u.scheme not in ('https', 'ssh', 'git') or not u.hostname or
            not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]*', u.hostname) or
            not re.fullmatch(r'/[\w.-]+(?:/[\w.-]+)*/?', u.path) or
            any(x in ('.', '..') for x in u.path.split('/')) or
            '?' in url or '#' in url or '%' in url or u.password is not None or
            ('@' in u.netloc and (u.scheme != 'ssh' or not re.fullmatch(r'[\w.-]+',u.username or ''))) or
            u.netloc.count('@')>1 or u.netloc.endswith(':') or u.port == 0):
        raise ValueError('Use HTTPS, git@host:path, ssh:// or git:// without embedded credentials.')
    return u


def ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def show(note, args):
    print('\n# ' + note + '\n' + args[0] + ' ' + ' '.join(ps_quote(v) for v in args[1:]), flush=True)


def call(args, folder=None, data=None, timeout=120, *, binary=False):
    ssh = shlex.quote(Path(shutil.which('ssh') or 'ssh').as_posix())
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='never',
               GH_PROMPT_DISABLED='1', GH_PAGER='cat', GIT_ALLOW_PROTOCOL='https:ssh:git',
               GIT_SSH_COMMAND=ssh+' -o BatchMode=yes -o StrictHostKeyChecking=yes -o ForwardAgent=no')
    for key in ('GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_ASKPASS','SSH_ASKPASS','GIT_TRACE','GIT_TRACE_CURL'):
        env.pop(key, None)
    return subprocess.run(args, cwd=folder, input=data, **({} if binary else dict(text=True, encoding='utf8', errors='replace')),
                          capture_output=True, timeout=timeout, env=env)


def read(args, folder=None):
    result = call(args, folder)
    if result.returncode:
        raise ValueError('Check the checkout, remote, current branch and tool permissions.')
    return result.stdout.strip()


def origin(path, push=False):
    if not (Path(path)/'.git').exists():
        raise ValueError('Select a trusted repository root containing .git.')
    urls = read(['git','remote','get-url', *(['--push'] if push else []), '--all','origin'],path)
    endpoint(urls)
    return urls


def remember(ui, url, path=''):
    endpoint(url)
    items = [[url, str(path)]] + [x for x in ui.data.get('repos', []) if x != [url, str(path)]]
    ui.remember('repos', items)


def pick(ui, title, labels):
    if not labels:
        raise ValueError('No entries available.')
    start = 0
    while True:
        rows = [(str(i+1), '>', label) for i,label in enumerate(labels[start:start+9])]
        if start:
            rows.append(('P','<','Previous page'))
        if start+9 < len(labels):
            rows.append(('N','>','Next page'))
        result = ui.menu(title, rows + [('B','<','Back')])
        if result == 'B':
            raise Jump('BACK')
        if result.isdigit():
            return start + int(result)-1
        start += 9 if result == 'N' else -9


def select(ui):
    action = ui.menu('Select repository', [('H','#','Repository history'),('U','+','Add URL'),
                                            ('D','+','Add existing checkout'),('B','<','Back')])
    if action == 'H':
        from repository_history import grid
        return grid(ui)
    elif action == 'D':
        path = destination(ui.ask('Absolute checkout directory'))
        from repo_browser import register
        return register(ui,path)
    elif action == 'U':
        url = ui.ask('Repository URL without credentials')
        path = ''
    else:
        return
    remember(ui,url,path)


def destination(text):
    path = Path(text).expanduser()
    if not path.is_absolute() or not text.isprintable():
        raise ValueError('Use an absolute path on the selected machine.')
    return path.resolve()


def authentication(error):
    return any(x in error.lower() for x in ('authentication failed','invalid username','invalid credentials',
        'permission denied (publickey','could not read username','could not read password',
        'cannot prompt because user interactivity has been disabled','http 401','returned error: 401','invalid token','password authentication'))


def login(ui, url):
    u = endpoint(url)
    if u.scheme == 'git':
        print('git:// has no authentication. Select HTTPS or SSH instead.')
        return
    if u.scheme == 'ssh':
        print('Verify the Git server host key separately. Choose when the agent should unload the key.')
        if ui.ask('Load an existing private key into ssh-agent? Type ADD') == 'ADD':
            key = destination(ui.ask('Absolute private key path'))
            if not key.is_file() or key.suffix == '.pub':
                raise ValueError('Choose an existing private key.')
            ttl = git_credentials.agent_lifetime(ui.ask)
            if not ttl:
                return
            if subprocess.run(['ssh-add','-t',ttl,str(key)]).returncode:
                raise ValueError('Check your SSH agent and key.')
        return
    scoped = git_credentials.Vault('Git repository',url)
    if scoped.path.exists():
        choice = ui.ask('Repository login | F forget | N replace | Enter back').strip().upper()
        if choice=='F':
            scoped.check()
            scoped.path.unlink(missing_ok=True)
            print('Local repository token removed. Revoke it separately at the provider.')
            return
        if choice!='N':
            return
    print('Store a repository-scoped access token on this machine using the encrypted vault for',url)
    if ui.ask('Save credentials for future Git operations? Type SAVE') != 'SAVE':
        return
    user = ui.ask('Git username')
    if not re.fullmatch(r'[A-Za-z0-9_.@+-]{1,160}', user):
        raise ValueError('Invalid username.')
    token = ui.ask('Access token (hidden, blank cancels)', secret=True)
    if not token:
        return
    if not token.isprintable() or token != token.strip():
        raise ValueError('Invalid token.')
    until = git_credentials.expiration(ui.ask)
    if until:
        scoped.write(user,token,until)
        print('Saved for this repository until',until,'| Retry the reviewed operation.')


def failure_code(stderr):
    """Map known Git diagnostics to safe, actionable messages without storing stderr."""
    text = stderr.lower()
    for code, phrases in (
        ('lock', ('index.lock','another git process')),
        ('pathspec', ('pathspec','did not match any files','outside repository')),
        ('ignored', ('ignored by one of your .gitignore','ignored by one of your gitignore')),
        ('identity', ('author identity unknown','unable to auto-detect email','committer identity unknown')),
        ('conflict', ('unmerged files','unresolved conflict','fix conflicts')),
        ('file-access', ('read-only file system','unable to index file','insufficient permission','access is denied')),
        ('rejected', ('non-fast-forward','rejected','fetch first','protected branch')),
        ('network', ('failed to connect','could not resolve','timed out','network is unreachable')),
        ('host-key', ('host key verification failed','remote host identification has changed')),
        ('hook', ('pre-commit hook','commit-msg hook','hook declined')),
        ('disk', ('no space left','disk quota exceeded')),
    ):
        if any(word in text for word in phrases):
            return code
    if authentication(text):
        return 'auth'
    return 'file-access' if 'permission denied' in text else 'command'


def index_state(path):
    # Compare tracked entries, including conflict stages. Never save filenames in logs.
    try:
        result = call(['git','ls-files','--stage','-z'],path)
        return result.stdout if result.returncode==0 else None
    except (OSError,subprocess.SubprocessError):
        return None


def stage_path(ui,path):
    name = ui.ask('File or folder (Enter to select a changed file)')
    if not name:
        result = call(['git','status','--porcelain=v1','-z','--no-renames','--untracked-files=all'],path)
        if result.returncode:
            run_history.reason(ui,failure_code(result.stderr))
            raise ValueError('Could not list changed files.')
        rows = result.stdout
        changed = [r[3:] for r in rows.split('\0') if len(r)>3 and r[1]!=' ']
        if not changed:
            run_history.reason(ui,'no-changes')
            raise ValueError('No unstaged files. Use M for changes already staged.')
        name = changed[pick(ui,'Select one changed file',[ascii(x) for x in changed])]
    if len(name)>1 and name[0]==name[-1] and name[0] in ('"',"'"):
        name = name[1:-1]
    candidate = Path(name)
    if not name or '..' in candidate.parts or candidate.drive and not candidate.is_absolute():
        run_history.reason(ui,'invalid-path')
        raise ValueError('Use a path inside this checkout.')
    if candidate.is_absolute():
        try:
            candidate = candidate.relative_to(path)
        except ValueError:
            run_history.reason(ui,'invalid-path')
            raise ValueError('Path is outside the selected checkout.') from None
    if any(part.lower()=='.git' for part in candidate.parts):
        run_history.reason(ui,'invalid-path')
        raise ValueError('Git metadata cannot be staged.')
    return candidate.as_posix()


def execute(ui, action, note, args, path, url, write=False, display=True, *, guard=None):
    with run_history.operation(ui,action):
        return _execute(ui,action,note,args,path,url,write,display,guard)


def check_pending(ui):
    if ui.data.get('pending'):
        run_history.reason(ui,'pending')
        raise ValueError('Use Q to inspect the pending operation. No command was run for this change.')


def _execute(ui, action, note, args, path, url, write, display, guard=None):
    before_index = None
    if write:
        check_pending(ui)
    args = git_credentials.git_command(args,url)
    show(note, args)
    if write:
        if action=='commit' and vars(ui).get('_commit_input'):
            print('Commit message and comment:',args[args.index('-m')+1],sep='\n')
            if ui.ask('Commit now? Y commit | N cancel',confirm=True) != 'APPLY':
                raise Jump('BACK')
        elif action in ('stage','unstage') and vars(ui).get('_commit_input'):
            if ui.ask(action.capitalize()+' selected changes? [y/N]',confirm=True) != 'APPLY':
                raise Jump('BACK')
        elif ui.ask('Type APPLY to execute this command') != 'APPLY':
            raise Jump('BACK')
        if guard:
            guard()
        if action=='stage':
            before_index = index_state(path)
        ui.remember('pending',[action,url,str(path or '')])
    try:
        result = call(args,path)
    except FileNotFoundError:
        if write:
            ui.remember('pending',False)
        raise ValueError('Install ' + args[0] + ' on this machine and check PATH.') from None
    # Only allow known whitespace diagnostics. Never relax conflict-marker
    # checks or expose Git's echoed source lines in the browser or receipt.
    if action=='whitespace' and result.returncode==2 and vars(ui).get('_commit_input'):
        warnings = [line for line in result.stdout.split('\n') if line and not line.startswith('+')]
        if warnings and not result.stderr.strip() and all(
                line.isprintable() and re.fullmatch(
                    r'.+:\d+: (?:trailing whitespace|new blank line at EOF|space before tab in indent)\.',line)
                for line in warnings):
            print('Staged whitespace warnings',*warnings,sep='\n')
            run_history.step(ui,'whitespace-warning',2,False)
            if ui.ask('Keep whitespace and open commit editor? [y/N]',confirm=True)!='APPLY':
                raise Jump('BACK')
            return ''
    ok = result.returncode == 0
    run_history.step(ui,action,result.returncode,write)
    if not ok:
        code = failure_code(result.stderr)
        if action=='whitespace' and result.stdout.strip():
            code = 'whitespace'
        run_history.reason(ui,code)
        if action=='stage' and before_index is not None and index_state(path)==before_index:
            ui.remember('pending',False)
            print('Index entries unchanged. You can retry staging.')
        if code!='command':
            print(run_history.REASONS[code])
        if action in ('clone','pull','push','verify'):
            from provider_access import explain
            explain(result.stderr,url)
        if action in ('push','pull','clone') and authentication(result.stderr):
            print('Git authentication failed. No automatic retry.')
            ui.remember('pending',False)
            if vars(ui).get('_commit_input'):
                raise ValueError('Authentication failed. D Sign-in > R Test remote or N Set up token. Retry after sign-in.')
            if urlsplit(url).netloc in git_credentials.SITES and url.startswith('https://'):
                from provider_access import menu
                from forge_providers import PROVIDERS
                name = next(p.name for p in PROVIDERS if p.site==endpoint(url).hostname)
                if ui.ask('Type SETUP to create or save a token or configure SSH')=='SETUP':
                    menu(ui,name,url)
            else:
                login(ui,url)
        elif action=='stage':
            print('Use Y then D for checkout diagnostics. Press D then Enter to pick a changed file.')
        elif args[0]=='gh':
            print('Check workflow permissions, ref and connectivity.')
            show('Check GitHub CLI login on the selected host', ['gh','auth','status','--hostname','github.com'])
        elif 'host key verification failed' in result.stderr.lower():
            print('Check the Git host fingerprint against trusted inventory. Do not bypass verification.')
        elif 'repository not found' in result.stderr.lower():
            print('Check the URL and private repository access. Use K to set up credentials.')
        elif any(msg in result.stderr.lower() for msg in ('failed to connect','could not resolve','timed out')):
            print('Network connection failed. Check DNS, proxy and firewall settings.')
        elif 'non-fast-forward' in result.stderr or 'rejected' in result.stderr:
            print('Push rejected. Inspect divergence and branch protection before retrying.')
        else:
            print('Check network, host trust, remote permissions, checkout and branch state.')
        raise Jump('BACK')
    if write and action != 'push':
        ui.remember('pending',False)
    if display:
        print(''.join(c for c in result.stdout if c.isprintable() or c=='\n') or 'Command succeeded.')
    return result.stdout


def github(ui,url):
    u=endpoint(url)
    repo=u.path.strip('/').removesuffix('.git')
    if u.hostname!='github.com' or u.port or not re.fullmatch(r'[\w.-]+/[\w.-]+',repo):
        raise ValueError('GitHub Actions requires a github.com owner/repository URL.')
    scope=['--repo','github.com/'+repo]
    action=ui.menu(repo,[('W','>','List workflows'),('D','>','Dispatch workflow'),
                         ('R','>','Recent runs'),('J','>','View run'),('T','>','Retry failed jobs'),
                         ('C','>','Cancel run'),('B','<','Back')])
    if action=='B':
        return
    workflow=action in 'WD'
    args=(['workflow','list','--limit','100','--json','id,name,state'] if workflow else
          ['run','list','--limit','100','--json','databaseId,workflowName,status,conclusion,headBranch'])
    raw=execute(ui,'actions','Read GitHub Actions metadata',['gh',*args,*scope],None,url,display=False)
    rows=json.loads(raw)
    labels=[' '.join(str(v) for v in x.values() if v).replace('\n',' ') for x in rows]
    labels=[''.join(c for c in x if c.isprintable()) for x in labels]
    if action in ('W','R'):
        print('\n'.join(labels) or 'No results.')
        return
    row=rows[pick(ui,repo,labels)]
    ident=str(int(row['id' if workflow else 'databaseId']))
    if action=='D':
        ref=ui.ask('Branch or tag to run')
        if not re.fullmatch(r'[\w][\w./-]*',ref):
            raise ValueError('Enter a branch or tag.')
        cmd=['workflow','run',ident,'--ref',ref]
        print('This workflow can deploy or incur costs. Only dispatch workflows with default inputs.')
    else:
        cmd={'J':['run','view',ident], 'T':['run','rerun',ident,'--failed'],
             'C':['run','cancel',ident]}[action]
    execute(ui,'workflow' if workflow else 'run','Review selected GitHub Actions operation',
            ['gh',*cmd,*scope],None,url,action!='J')

def clone(ui,url,dest):
    if endpoint(url).scheme=='git' and ui.ask('Unauthenticated transport. Type TRUST')!='TRUST':
        raise Jump('BACK')
    if dest.exists() or dest.is_symlink() or not dest.parent.is_dir():
        raise ValueError('Choose a new directory under an existing parent.')
    execute(ui,'clone','Clone into a new directory without overwriting files',
            [*GIT,'clone','--',url,str(dest)],None,url,True)
    if origin(dest)!=url:
        raise ValueError('Check the resulting origin before continuing.')
    remember(ui,url,dest)


def dispatch(ui,key):
    names = {'U':'pull','P':'push','S':'status','M':'commit','D':'stage','Q':'review'}
    if key not in names:
        return _dispatch(ui,key)
    with run_history.operation(ui,names[key]):
        if key in ('U','P','M','D'):
            check_pending(ui)
        return _dispatch(ui,key)


def _dispatch(ui,key):
    if key in ('W','E','J','O'):
        from repo_browser import active, remotes, workspace
        if key=='W':
            return workspace(ui)
        if key=='E':
            return remotes(ui)
        return active(ui,local=key=='J')
    if key=='N':
        return select(ui)
    if key=='Q':
        pending=ui.data.get('pending')
        if pending:
            print('Earlier operation awaiting review:', *pending)
            print('This is a local safety marker. Clearing it cannot undo or retry the operation.')
            action = pending[0]
            if action=='test-push' and len(pending)==4:
                print('Compare the recorded commit to the test branch before clearing.')
                show('Verify the remote test branch',['git','ls-remote','--refs',pending[1],pending[2]])
            elif action in ('push','pull','commit','stage','unstage','remote'):
                print('Check the recorded checkout. Compare local and remote branches for pushes and pulls.')
                if len(pending)>2 and pending[2]:
                    print('Set-Location -LiteralPath '+ps_quote(pending[2]))
                print('git status --short --branch')
                if action in ('push','pull'):
                    print('git rev-parse HEAD')
                    print('git ls-remote origin "refs/heads/$(git branch --show-current)"')
            elif action=='clone':
                print('Inspect the clone destination and its origin before retrying.')
            else:
                print('Inspect the provider or local operation history before retrying.')
            if ui.ask('Type REVIEWED after checking the result')=='REVIEWED':
                ui.remember('pending',False)
                run_history.reason(ui,'reviewed')
            else:
                run_history.reason(ui,'retained')
        else:
            run_history.reason(ui,'none')
        return
    if not ui.data.get('repos'):
        select(ui)
    if not ui.data.get('repos'):
        return
    url,folder=ui.data['repos'][0]
    u=endpoint(url)
    if key=='A':
        return github(ui,url)
    if key=='K':
        if u.hostname in git_credentials.SITES and not u.port:
            from provider_access import menu
            from forge_providers import PROVIDERS
            return menu(ui,next(p.name for p in PROVIDERS if p.site==u.hostname),url,folder)
        return login(ui,url)
    if key in ('U','P') and u.scheme=='git':
        if key=='P':
            raise ValueError('Use HTTPS or SSH to push.')
        if ui.ask('Unauthenticated git:// transport. Type TRUST for a trusted network')!='TRUST':
            return
    if key=='C':
        dest=destination(ui.ask('Absolute clone destination or existing checkout'))
        if (dest/'.git').exists():
            from repo_browser import register
            return register(ui,dest,url)
        return clone(ui,url,dest)
    if not folder:
        raise ValueError('Clone first or add an existing checkout with N.')
    path=destination(folder)
    if origin(path)!=url or (key=='P' and origin(path,True)!=url):
        raise ValueError('Origin changed or push URL differs. Check remote settings.')
    print('# Work in the selected checkout\nSet-Location -LiteralPath '+ps_quote(path))
    def git(action,note,args,write=False):
        return execute(ui,action,note,[*GIT,*args],path,url,write)
    git('status','Review branch, index and local changes',['status','--short','--branch'])
    if key=='S':
        return
    if key=='D':
        name=stage_path(ui,path)
        args=['--literal-pathspecs','add','--',name]
        git('preview','Preview the literal staging path',['--literal-pathspecs','add','--dry-run','--',name])
        before_index=index_state(path)
        git('stage','Stage only the reviewed path',args,True)
        if before_index is not None and index_state(path)==before_index:
            run_history.reason(ui,'unchanged-index')
        git('index','Review the resulting index',['diff','--cached','--stat'])
    if key=='M':
        if not git('index','Review all staged files',['diff','--cached','--stat']).strip():
            run_history.reason(ui,'empty')
            raise ValueError('Stage changes first.')
        git('whitespace','Check staged whitespace',['diff','--cached','--check'])
        reviewed = index_state(path)
        if reviewed is None:
            raise ValueError('Cannot read the staged changes.')
        prompt = vars(ui).get('_commit_input')
        message = prompt(path,None) if prompt else ui.edit('Commit subject, blank line and explanation').strip()
        if not message:
            raise Jump('BACK')
        def verify_index():
            if index_state(path)!=reviewed:
                raise ValueError('Staged changes changed during review. Review the index again.')
        execute(ui,'commit','Commit only the reviewed index',[*GIT,'commit','-m',message],path,url,True,guard=verify_index)
        git('head','Verify the new commit ID',['rev-parse','HEAD'])
    if key in ('P','U'):
        branch=read(['git','symbolic-ref','--short','HEAD'],path)
        if not branch or branch.startswith('-') or not branch.isprintable():
            raise ValueError('Select a branch first.')
        if key=='U':
            if read(['git','status','--porcelain'],path):
                run_history.reason(ui,'dirty')
                raise ValueError('Pull requires a clean worktree.')
            before = call(['git','rev-parse','--verify','HEAD'],path)
            git('pull','Fast-forward only from the matching origin branch',
                ['pull','--ff-only','origin','refs/heads/'+branch],True)
            after = read(['git','rev-parse','HEAD'],path)
            run_history.reason(ui,'unchanged' if before.stdout.strip()==after else 'updated')
        else:
            ref='refs/heads/'+branch
            sha=read(['git','rev-parse','HEAD'],path)
            print('Publishing',sha,'to',url,ref)
            git('push','Publish the reviewed commit without force or tags',
                ['-c','push.followTags=false','push','origin',sha+':'+ref],True)
            result=git('verify','Verify the remote branch SHA',['ls-remote','--refs','origin',ref])
            if result.split()[:1]!=[sha]:
                raise ValueError('Remote SHA unverified. Inspect remote state.')
            ui.remember('pending',False)
            run_history.reason(ui,'verified')
    git('status','Verify checkout state',['status','--short','--branch'])
