# SPDX-License-Identifier: GPL-3.0-only
"""Shared navigation for local commits, remote Git snapshots and provider APIs."""
from pathlib import Path
import re
import tempfile

import git_ops as ops
from forge_providers import PROVIDERS, LIMIT, workspace_name
from runtime import Jump, ui as console


def text_view(title, data, working=False):
    if len(data) > LIMIT:
        raise ValueError('File exceeds the 1 MiB viewer limit.')
    try:
        codec = 'utf-16' if data.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig'
        text = data.decode(codec)
    except UnicodeError:
        raise ValueError('Binary file or unsupported text encoding.') from None
    if '\0' in text:
        raise ValueError('Binary file. No preview.')
    clean = ''.join(c if c.isprintable() or c in '\r\n\t' else '\ufffd' for c in text)
    lines = clean.expandtabs(4).splitlines() or ['(empty file)']
    if not console.VT:
        print(title, ' | READ ONLY', *lines, sep='\n')
        return
    import text_editor
    buf = text_editor.Buffer(clean,LIMIT)
    buf.pos = 0
    return text_editor.code_view(title,title.split('/')[-1],buf,working=working)


def choose(ui, title, load, label=str):
    page = 1
    while True:
        entries, more = load(page)
        labels = [label(entry) for entry in entries]
        if page > 1:
            labels.append('Previous API page')
        if more:
            labels.append('Next API page')
        if not labels:
            print('No entries in this location.')
            return None
        try:
            selected = ops.pick(ui,title,labels)
        except Jump as jump:
            if jump.args == ('BACK',):
                return None
            raise
        if selected < len(entries):
            return entries[selected]
        page += 1 if labels[selected]=='Next API page' else -1


def browse(ui, source, repo, ref):
    stack = [('', '')]
    while stack:
        folder, path = stack[-1]
        title = repo+' @ '+ref+' /'+path
        item = choose(ui,title,lambda page: source.tree(repo,ref,folder,page),
                      lambda x: ('[dir] ' if x[1] else '      ')+safe(x[0]))
        if item is None:
            stack.pop()
            continue
        name, directory, handle = item
        if directory:
            stack.append((handle,path+safe(name)+'/'))
        else:
            try:
                local = isinstance(source,Snapshot) and (Path(source.path)/'.git').exists()
                action = text_view(title+safe(name),source.blob(repo,ref,handle),working=local)
                if action=='WORK' and local:
                    from working_tree import open_file, browse as working_browser
                    root = Path(source.path).resolve()
                    if open_file(ui,root,path+name,set()):
                        working_browser(ui,root,focus=path+name)
            except ValueError as error:
                print(error)
            except Jump as jump:
                if jump.args != ('BACK',):
                    raise


def safe(value):
    return ''.join(c if c.isprintable() else '?' for c in value)


class Snapshot:
    def __init__(self, path):
        self.path = path

    def tree(self, repo, ref, folder, page):
        data = ops.read(['git','ls-tree','-z',folder or ref],self.path)
        entries = []
        for row in data.split('\0'):
            if row:
                fields, name = row.split('\t',1)
                mode, kind, oid = fields.split()
                if mode not in ('120000','160000'):
                    entries.append((name,kind=='tree',oid))
        return entries, False

    def blob(self, repo, ref, item):
        if int(ops.read(['git','cat-file','-s',item],self.path)) > LIMIT:
            raise ValueError('File exceeds the 1 MiB viewer limit.')
        result = ops.call(['git','cat-file','blob',item],self.path,binary=True)
        if result.returncode:
            raise ValueError('Cannot read blob.')
        return result.stdout


def snapshot(ui, url, path=None):
    ref = ui.ask('Branch, tag or HEAD',default='HEAD')
    if not re.fullmatch(r'[\w][\w./-]*',ref) or '..' in ref:
        raise ValueError('Invalid ref.')
    if path:
        sha = ops.read(['git','rev-parse','--verify',ref+'^{commit}'],path)
        return browse(ui, Snapshot(path),str(path),sha)
    remote = ops.endpoint(url)
    if remote.scheme == 'git' and ui.ask('Unauthenticated transport. Type TRUST')!='TRUST':
        return
    print('Fetch one snapshot of',url,ref,'into a temporary bare repository. Large downloads are possible.')
    if ui.ask('Type FETCH to proceed') != 'FETCH':
        return
    with tempfile.TemporaryDirectory(prefix='git-view-') as tmp:
        ops.read(['git','init','--bare','--quiet',tmp])
        args = [*ops.GIT,'fetch','--no-tags','--depth=1','--',url,ref]
        ops.show('Fetch without checkout or changes to your workspace',args)
        result = ops.call(ops.git_credentials.git_command(args,url),tmp)
        if result.returncode:
            from provider_access import explain
            explain(result.stderr,url)
            raise ValueError('Cannot fetch this ref. Check credentials, network and shallow fetch support.')
        browse(ui,Snapshot(tmp),url,'FETCH_HEAD')


def active(ui, local=False):
    if not ui.data.get('repos'):
        ops.select(ui)
    if ui.data.get('repos'):
        url, path = ui.data['repos'][0]
        if local and not path:
            raise ValueError('Select an existing checkout first.')
        snapshot(ui,url,path if local else None)


def provider_browser(ui, provider):
    action = ui.menu(provider.name+' repository browser',[
        ('P','>','Public workspace'),('M','>','My workspaces'),
        ('T','>','Named workspace with login'),('B','<','Back')])
    if action == 'B':
        return
    if action != 'P':
        provider.login(ui)
    while True:
        if action == 'M':
            def roots(page):
                names, more = provider.roots(page)
                if page==1 and provider.name!='Bitbucket':
                    names.insert(0,'')
                return names, more
            root = choose(ui,provider.name,roots,lambda x: safe(x) if x else 'All accessible repositories')
            if root is None:
                return
        else:
            field = 'workspace-'+provider.name
            value = ui.ask('Owner, group, workspace slug or HTTPS URL',default=ui.data.get(field,''))
            root = workspace_name(provider,value)
            ui.remember(field,root)
        while True:
            repo = choose(ui,provider.name+' / '+(root or 'My repositories'),
                          lambda page: provider.repositories(root,page),safe)
            if repo is None:
                break
            url = provider.url(repo)
            ops.endpoint(url)
            while True:
                cmd = ui.menu(url,[('F','>','Browse remote folders and files'),
                    ('C','>','Use checkout or clone via HTTPS'),('S','>','Use checkout or clone via SSH'),
                    ('H','>','Save URL to Git history'),('B','<','Back to repositories')])
                if cmd=='B':
                    break
                if cmd=='F':
                    ref = ui.ask('Branch, tag or HEAD',default='HEAD')
                    if not ref or not ref.isprintable() or ref in ('.','..'):
                        raise ValueError('Invalid ref.')
                    if provider.name=='Bitbucket' and ref=='HEAD':
                        info,_ = provider.get('/repositories/'+repo)
                        if not info.get('mainbranch'):
                            raise ValueError('No default branch in this repository.')
                        ref = info['mainbranch']['name']
                    browse(ui,provider,repo,ref)
                elif cmd=='H':
                    ops.remember(ui,url)
                    return True
                else:
                    if cmd=='S':
                        url='git@'+provider.site+':'+repo+'.git'
                    checkout(ui,url)
                    return True
        if action != 'M':
            return


def fingerprint(url):
    parsed = ops.endpoint(url)
    return (parsed.hostname, parsed.port, parsed.path.rstrip('/').removesuffix('.git'))


def checkout(ui,url):
    ops.endpoint(url)
    root = ops.destination(ui.ask('Absolute local workspace or existing checkout',
                                 default=ui.data.get('local-root','')))
    if not root.is_dir():
        raise ValueError('Choose an existing workspace directory.')
    single = (root/'.git').exists()
    name = fingerprint(url)[2].split('/')[-1]
    if not name or name in ('.','..') or name.endswith('.') or Path(name).is_reserved():
        raise ValueError('Cannot derive a safe checkout folder.')
    target = root if single else root / name
    if not single:
        ui.remember('local-root',str(root))
    if target.is_symlink() or target.resolve()!=target:
        raise ValueError('Choose a direct directory, not an alias.')
    if target.exists():
        if not (target/'.git').exists():
            raise ValueError('Destination already exists without a checkout. Choose another workspace.')
        return register(ui,target,url)
    # Reuse renamed checkouts already registered in this workspace.
    for saved, local in ui.data.get('repos',[]):
        if local and fingerprint(saved)==fingerprint(url) and Path(local).parent==root and (Path(local)/'.git').exists():
            return register(ui,Path(local),url)
    ops.clone(ui,url,target)


def register(ui,path,url=None):
    if not (path/'.git').exists():
        raise ValueError('Select the repository root.')
    names = ops.read(['git','remote'],path).splitlines()
    if 'origin' in names:
        existing = ops.origin(path)
        if url and fingerprint(existing)!=fingerprint(url):
            raise ValueError('Different origin. Existing checkout untouched. Choose another directory or add a named remote.')
        url = existing
        print('Reusing',path,'| origin',url)
    else:
        url = url or ui.ask('Missing origin. Enter its URL without credentials')
        add_remote(ui,path,'origin',url)
    ops.remember(ui,url,path)


def add_remote(ui,path,name,url):
    ops.endpoint(url)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',name):
        raise ValueError('Enter a simple remote name.')
    if name in ops.read(['git','remote'],path).splitlines():
        raise ValueError('Remote already exists. No URL replaced.')
    print('# Selected checkout\nSet-Location -LiteralPath '+ops.ps_quote(path))
    ops.execute(ui,'remote','Add a remote without changing existing URLs',
                ['git','remote','add',name,url],path,url,True)
    if ops.read(['git','remote','get-url',name],path)!=url:
        raise ValueError('Check Git URL rewrites before proceeding.')


def remotes(ui):
    if not ui.data.get('repos') or not ui.data['repos'][0][1]:
        raise ValueError('Select an existing checkout with N then D.')
    url,folder = ui.data['repos'][0]
    path = ops.destination(folder)
    if ops.origin(path)!=url:
        raise ValueError('Origin changed. Select the checkout again.')
    while True:
        rows = []
        for name in ops.read(['git','remote'],path).splitlines():
            if not re.fullmatch(r'[\w][\w.-]*',name):
                continue
            for direction,flags in [('fetch',[]),('push',['--push'])]:
                for value in ops.read(['git','remote','get-url',*flags,'--all',name],path).splitlines():
                    try:
                        ops.endpoint(value)
                    except ValueError:
                        print('Hidden unsupported or sensitive remote:',name)
                    else:
                        rows.append((name,direction,value))
        action = ui.menu(str(path),[('A','+','Add named remote'),('F','>','Browse remote snapshot'),
            ('L','>','List fetch and push URLs'),('B','<','Back')])
        if action=='B':
            return
        labels = [' | '.join(row) for row in rows]
        if action=='A':
            add_remote(ui,path,ui.ask('New remote name',default='upstream'),ui.ask('New remote URL'))
        elif action=='F':
            snapshot(ui,rows[ops.pick(ui,'Choose remote',labels)][2])
        else:
            text_view('Configured Git remotes','\n'.join(labels).encode())


def workspace(ui):
    options = [('1','>','GitHub'),('2','>','GitLab.com'),('3','>','Bitbucket Cloud'),
               ('U','>','Git URL | reuse or clone'),('F','>','Browse any Git URL'),
               ('L','>','Browse local workspace'),('B','<','Back')]
    key = ui.menu('Workspaces and repository files',options)
    if key in ('1','2','3'):
        return provider_browser(ui,PROVIDERS[int(key)-1]())
    if key=='U':
        return checkout(ui,ui.ask('Remote Git URL without credentials'))
    if key=='F':
        return snapshot(ui,ui.ask('Remote Git URL without credentials'))
    if key=='L':
        root = ops.destination(ui.ask('Absolute workspace directory',default=ui.data.get('local-root','')))
        if not root.is_dir():
            raise ValueError('Choose an existing workspace.')
        if (root/'.git').exists():
            path = root
        else:
            ui.remember('local-root',str(root))
            repos = []
            for p in sorted(root.iterdir()):
                try:
                    if not p.is_symlink() and p.resolve()==p and (p/'.git').exists():
                        repos.append(p)
                except OSError:
                    continue
            path = repos[ops.pick(ui,'Local checkouts | immediate children only',[safe(p.name) for p in repos])]
        choice = ui.menu(str(path),[('F','>','Read committed folders and files'),
                         ('D','>','Register checkout and manage remotes'), ('B','<','Back')])
        if choice=='F':
            return snapshot(ui,None,path)
        if choice=='D':
            register(ui,path)
            return remotes(ui)
