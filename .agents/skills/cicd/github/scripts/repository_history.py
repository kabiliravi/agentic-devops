# SPDX-License-Identifier: GPL-3.0-only
"""Repository history across providers, using the existing per-user JSON preferences."""
import os
from pathlib import Path
import subprocess

import git_ops as git
from runtime import Jump, ui as console

OTHER = 'Other Git server'
HOSTS = {'github.com':'GitHub', 'ssh.github.com':'GitHub',
         'gitlab.com':'GitLab', 'altssh.gitlab.com':'GitLab',
         'bitbucket.org':'Bitbucket', 'ssh.bitbucket.org':'Bitbucket',
         'altssh.bitbucket.org':'Bitbucket'}


def provider_for(url):
    return HOSTS.get(git.endpoint(url).hostname, OTHER)


def workspace():
    # Standalone exports and temporary SSH bundles have no enclosing skills checkout.
    script = Path(__file__).resolve()
    skills = next((p for p in script.parents if p.name=='skills' and p.parent.name=='.agents'),None)
    if not skills or os.getenv('SKILL_REMOTE_STAGE'):
        return None
    repo = skills.parent.parent
    parent = repo.parent
    if (repo/'.git').exists() and parent != parent.parent and parent != Path.home().resolve():
        return parent
    return None


def inspect_folder(root, recursive=False):
    """Read local origins only. Stop at checkout boundaries and skip junctions."""
    if not root.is_dir():
        raise ValueError('Select an existing parent directory.')
    found, skipped = [], 0
    todo = [root]
    while todo:
        path = todo.pop()
        try:
            if path.is_symlink() or path.resolve()!=path or not str(path).isprintable():
                continue
            if (path/'.git').exists():
                url = git.origin(path)
                found.append([url,str(path)])
            elif path==root or recursive:
                for child in sorted(path.iterdir(),reverse=True):
                    try:
                        if not child.name.startswith('.') and child.is_dir():
                            todo.append(child)
                    except OSError:
                        skipped += 1
        except (ValueError,OSError,subprocess.SubprocessError):
            skipped += 1
    return found, skipped


def merge(app, incoming):
    rows = list(app.data.get('repos',[]))
    seen = {(url,os.path.normcase(path)) for url,path in rows}
    added = 0
    for url,path in incoming:
        git.endpoint(url)
        pair = (url,os.path.normcase(path))
        if pair not in seen:
            rows.append([url,path])
            seen.add(pair)
            added += 1
    if added:
        app.remember('repos',rows)
    return added


def initial_import(app):
    if app.data.get('history_initialized'):
        return ''
    root = workspace()
    note = ''
    if root:
        print('Importing local checkouts once from',root,flush=True)
        found, skipped = inspect_folder(root)
        added = merge(app,found)
        note = f'{root} | {added} added, {skipped} skipped'
    app.remember('history_initialized',True)
    return note


def entries(app, provider=None, local=False, search='', *, folder='', remote='', provider_text=''):
    rows = []
    for row in app.data.get('repos',[]):
        if not (isinstance(row,list) and len(row)==2 and all(isinstance(x,str) for x in row)):
            continue
        url,path = row
        try:
            name = provider_for(url)
        except ValueError:
            continue
        if (provider and provider!=name) or (local and not path) or (path and not path.isprintable()):
            continue
        if (provider_text.casefold() in name.casefold() and folder.casefold() in path.casefold()
                and remote.casefold() in url.casefold()
                and any(search.casefold() in value.casefold() for value in (name,path,url))):
            rows.append((name,path,url))
    return rows


def paint(rows, index, title, offset, note):
    width, height = console.size()
    page = max(1,height-1)
    start = index//page*page
    visible = rows[start:start+page]
    labels = ('Git provider','Local cloned path','Remote path')
    formatted = [(p,local or '(URL only)',url) for p,local,url in visible]
    full = [max(len(r[i]) for r in [labels,*formatted]) for i in range(3)]
    prefix = max(4,len(str(len(rows)))+2)
    sizes = full[:]
    if console.VT:
        sizes[0] = min(full[0],max(8,width//5))
        space = max(16,width-prefix-sizes[0]-6)
        sizes[1] = min(full[1], max(space//2,space-full[2]))
        sizes[2] = space-sizes[1]
    def cell(value,i,header=False):
        size = sizes[i]
        pos = min(offset,max(0,len(value)-size)) if i and not header else 0
        return value[pos:pos+size].ljust(size)
    def line(label,row,header=False):
        return label.ljust(prefix)+' | '.join(cell(v,i,header) for i,v in enumerate(row))
    body = [line('#',labels,True)]
    for i,row in enumerate(formatted,start):
        label = ('>' if i==index else ' ')+str(i+1)
        text = line(label,row)
        body.append(console.paint(text,'30;106') if i==index and console.VT else text)
    if not visible:
        body.append('No matches. F resets filters. A imports a folder. E enters a path.')
    hints = ['Enter Open','P Provider','L Local path','U Remote URL','/ Find','F Reset filters',
             'A Add folder','E Enter path','D Remove row','C Clear history','B Back']
    status = note or 'Arrows select / scroll | PgUp PgDn | I Full paths | R Recursive import'
    if console.VT:
        console.frame(title,body,status,hints,index,max(1,len(rows)))
    else:
        print(title,*body,status,' | '.join(hints),sep='\n')
    return page


def grid(app, provider=None, local=False, manual=None):
    note = initial_import(app)
    index = offset = 0
    filters = {}
    fields = {'P':'provider_text','L':'folder','U':'remote','/':'search'}
    labels = {'P':'Provider','L':'Local path','U':'Remote URL','/':'Any column'}
    while True:
        rows = entries(app,provider,local,**filters)
        index = min(index,max(0,len(rows)-1))
        title = (provider or 'All providers')+(' / Local checkouts' if local else ' / History')
        title += ' | '+str(len(rows))
        for key,field in fields.items():
            if filters.get(field):
                title += ' | '+labels[key]+'='+filters[field]
        with console.screen():
            while True:
                page = paint(rows,index,title,offset,note)
                key = console.key().upper()
                note = ''
                if key in ('UP','DOWN','PGUP','PGDN','END','HOME'):
                    index = console.move(key,index,page,len(rows))
                    offset = 0
                elif key in ('LEFT','RIGHT'):
                    offset = max(0,offset+(12 if key=='RIGHT' else -12))
                else:
                    break
        if key in ('B','BACK','ESC','X','Q'):
            raise Jump('BACK')
        if key=='F':
            provider = None
            filters.clear()
            index = offset = 0
            continue
        if key in fields:
            prompt = labels[key]+' contains (blank clears)'
            if key=='P':
                prompt = 'Provider name or part | 1 GitHub, 2 GitLab, 3 Bitbucket, 4 Other, blank all'
            value = app.ask(prompt).strip()
            if key=='P':
                provider = {'1':'GitHub','2':'GitLab','3':'Bitbucket','4':OTHER}.get(value)
                if provider:
                    value = ''
            filters[fields[key]] = value
            index = offset = 0
            index = offset = 0
            continue
        if key=='E':
            if manual:
                manual(app,provider)
            else:
                from repo_browser import register
                register(app,git.destination(app.ask('Absolute checkout path')))
            return provider_for(app.data['repos'][0][0])
        if key in ('A','R'):
            recursive = key=='R'
            root = git.destination(app.ask('Parent directory to import',default=app.data.get('history_parent','')))
            print('Inspecting',root,'recursively' if recursive else 'and immediate checkouts only',flush=True)
            found, skipped = inspect_folder(root,recursive)
            print(len(found),'validated origins across all providers,',skipped,'skipped.')
            if found and app.ask('Type IMPORT to add to history')=='IMPORT':
                count = merge(app,found)
                app.remember('history_parent',str(root))
                note = f'{count} added across all providers. H on the provider menu shows all.'
                index = offset = 0
            continue
        if key=='C':
            count = len(app.data.get('repos',[]))
            if count and app.ask(f'Type CLEAR to forget all {count} entries across every provider. Files stay on disk')=='CLEAR':
                app.remember('repos',[])
                note = 'History cleared. No checkout or credential was deleted.'
            continue
        if key.isdecimal() and 1<=int(key)<=len(rows):
            index = int(key)-1
            key = 'ENTER'
        if not rows:
            continue
        name,path,url = rows[index]
        if key=='I':
            console.show_help('Repository',name+'\n'+(path or '(URL only)')+'\n'+url)
        if key in ('D','DEL','DELETE'):
            print(name,path,url,sep=' | ')
            if app.ask('Type REMOVE to forget only this row. Files stay on disk')=='REMOVE':
                current = list(app.data['repos'])
                current.remove([url,path])
                app.remember('repos',current)
                note = 'Removed one history entry.'
        if key=='ENTER':
            try:
                if path and git.origin(git.destination(path))!=url:
                    raise ValueError('Origin changed.')
            except (ValueError,OSError,subprocess.SubprocessError):
                note = 'Checkout missing or changed. E to register its current path, D to forget.'
                continue
            git.remember(app,url,path)
            return name
