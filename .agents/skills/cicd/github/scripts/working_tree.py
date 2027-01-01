# SPDX-License-Identifier: GPL-3.0-only
"""Working-tree browser and reviewed Git actions for literal paths."""
from contextlib import ExitStack, contextmanager, redirect_stdout
from io import StringIO
import os
import sys
import textwrap
import re
from pathlib import Path, PureWindowsPath
import stat
import tempfile

import git_ops as git
from file_details import Details, row
import text_editor as editor
from forge_providers import LIMIT
from runtime import Jump, ui as console


CONFLICTS = {'UU','AA','DD','AU','UA','DU','UD'}


def staging_label(xy):
    if xy in CONFLICTS:
        return 'Conflict'
    if xy == '* ':
        return 'Changed'
    if xy == '  ':
        return ''
    if xy == '??' or xy[0] == ' ':
        return 'Unstaged'
    return 'Staged' if xy[1] == ' ' else 'Partial'


def inventory(root):
    def records(*args):
        result = git.call(['git',*args],root,binary=True)
        if result.returncode:
            raise ValueError('Cannot read Git file list.')
        return [x.decode('utf8') for x in result.stdout.split(b'\0') if x]
    files = dict.fromkeys(records('ls-files','-z','--cached','--others','--exclude-standard'),'  ')
    for row in records('status','--porcelain=v1','-z','--no-renames','--untracked-files=all'):
        files[row[3:]] = row[:2]
    return {n:s for n,s in files.items() if n.isprintable() and not n.endswith('/')}


def checked(root,name):
    path = root/name
    if (not name or Path(name).is_absolute() or '..' in Path(name).parts
            or '.git' in [p.lower() for p in Path(name).parts]
            or not path.is_relative_to(root) or path.resolve()!=path
            or path.is_symlink() or not path.is_file() or path.stat().st_nlink!=1):
        raise ValueError('Open a regular file inside this checkout. Links and submodules are excluded.')
    if path.stat().st_size>LIMIT:
        raise ValueError('Editor limit is 1 MiB.')
    return path


def decode(data):
    bom = next((b for b in (b'\xef\xbb\xbf',b'\xff\xfe',b'\xfe\xff') if data.startswith(b)),b'')
    encoding = {b'\xff\xfe':'utf-16-le',b'\xfe\xff':'utf-16-be'}.get(bom,'utf8')
    text = data[len(bom):].decode(encoding)
    newline = '\r\n' if '\r\n' in text else '\r' if '\r' in text else '\n'
    normalized = editor.clean(text)
    def encode(value):
        return bom+value.replace('\n',newline).encode(encoding)
    if encode(normalized)!=data:
        raise ValueError('Mixed line endings or control characters. Cannot edit losslessly.')
    return normalized,encode


def save(root,name,original,data):
    if len(data)>LIMIT:
        raise ValueError('Encoded file exceeds 1 MiB.')
    path = checked(root,name)
    mode = path.stat().st_mode
    if not mode & stat.S_IWUSR or not os.access(path,os.W_OK):
        raise ValueError('File is read-only.')
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
        temp = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            out.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if checked(root,name).read_bytes()!=original:
            raise ValueError('File changed outside the editor. Reopen before saving.')
        os.chmod(temp,stat.S_IMODE(mode))
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)


def review_pending(app,root):
    pending = app.data.get('pending')
    if not pending:
        return 'No pending operation.'
    if len(pending)>2 and pending[2]==str(root):
        print('Current checkout status before review')
        result = git.call(['git','status','--short','--branch'],root)
        if not result.returncode:
            print(editor.clean(result.stdout))
    git.dispatch(app,'Q')
    if app.data.get('pending'):
        return 'Pending operation retained. F10 > Git > Review pending. No new write ran.'
    return 'Earlier operation reviewed. No automatic retry of the earlier command.'


def file_tree(files,prefix,changes,query):
    """Keep full paths as keys, independent of indentation, scrolling and folding."""
    nodes,groups = {},{}
    matching = set()
    for path,status in files.items():
        if changes and status=='  ' or query.casefold() not in path.casefold():
            continue
        if not changes and not query and not path.startswith(prefix):
            continue
        matching.add(path)
        name = path if changes or query else path[len(prefix):]
        if changes or '/' not in name or query:
            nodes[name] = status
        if changes:
            parent = ''
            for component in path.split('/')[:-1]:
                parent += component+'/'
                groups.setdefault(parent,[]).append(path)
                nodes[parent] = '* '
        elif not query and '/' in name:
            directory = name.split('/',1)[0]+'/'
            groups.setdefault(directory,[]).append(path)
            if status!='  ':
                nodes[directory] = '* '
            else:
                nodes.setdefault(directory,'  ')
    return nodes,groups,matching


def tree_order(name):
    parts = name.rstrip('/').split('/')
    return tuple((i==len(parts)-1 and not name.endswith('/'),part.casefold(),part)
                 for i,part in enumerate(parts))


def tree_label(name,collapsed):
    parts = name.rstrip('/').split('/')
    indent = '  '*(len(parts)-1)
    if name.endswith('/'):
        return indent+('[+] ' if name in collapsed else '[-] ')+parts[-1]+'/'
    return indent+parts[-1]


def branch_action(app,root,url,key):
    def run(action,note,*args,write=False,guard=None):
        return git.execute(app,action,note,[*git.GIT,*args],root,url,write,guard=guard)
    if key=='I':
        report = run('preview','Local and remote tracking branches','branch','-avv','--no-color')
        console.show_help('Branches',editor.clean(report))
        return
    if key=='F':
        if git.endpoint(url).scheme=='git' and app.ask('Unauthenticated git:// transport. Type TRUST')!='TRUST':
            raise Jump('BACK')
        run('fetch','Fetch origin without merging or pruning','fetch','--no-tags','--no-recurse-submodules','origin',write=True)
        return
    branch = git.read(['git','symbolic-ref','HEAD'],root)
    if not branch.startswith('refs/heads/') or not branch.isprintable():
        raise ValueError('Select a local branch first.')
    ref = 'refs/remotes/origin/'+branch.removeprefix('refs/heads/')
    target = git.call(['git','rev-parse','--verify',ref+'^{commit}'],root)
    if target.returncode:
        raise ValueError('No matching tracking branch. Fetch origin first.')
    sha = target.stdout.strip()
    head = git.read(['git','rev-parse','HEAD'],root)
    report = run('preview','Incoming commits from '+ref,'log','--oneline','--stat',head+'..'+sha)
    if key=='K':
        console.show_help('Incoming | '+ref,editor.clean(report) or 'No incoming commits.')
        return
    if head==sha or git.call(['git','merge-base','--is-ancestor',sha,head],root).returncode==0:
        git.run_history.reason(app,'unchanged')
        return
    if git.call(['git','merge-base','--is-ancestor',head,sha],root).returncode:
        raise ValueError('Branches diverged. Fast-forward is unavailable.')
    def verify():
        if git.read(['git','status','--porcelain'],root):
            raise ValueError('Fast-forward requires a clean checkout.')
        if (git.read(['git','symbolic-ref','HEAD'],root)!=branch
                or git.read(['git','rev-parse','HEAD'],root)!=head
                or git.read(['git','rev-parse',ref],root)!=sha):
            raise ValueError('Branch changed during review. Inspect incoming commits again.')
    verify()
    run('merge','Fast-forward to the reviewed commit from '+ref,'merge','--ff-only',sha,write=True,guard=verify)
    if run('head','Verify fast-forward','rev-parse','HEAD').strip()!=sha:
        raise ValueError('Unexpected HEAD after fast-forward. Inspect the checkout.')


def operate(app,root,names,key):
    if key in ('D','U','M','P','L','A','F','Y') and app.data.get('pending'):
        message = review_pending(app,root)
        if app.data.get('pending'):
            raise ValueError(message)
    action = {'D':'stage','U':'unstage','M':'commit','V':'diff','H':'history','P':'push',
              'L':'pull','A':'commit','T':'status','F':'fetch','Y':'merge',
              'K':'incoming','I':'branches'}[key]
    with git.run_history.operation(app,action):
        return checked_operation(app,root,names,key)


def checked_operation(app,root,names,key):
    url,folder = app.data['repos'][0]
    if git.destination(folder)!=root or git.origin(root)!=url:
        raise ValueError('Checkout or origin changed. Reopen the repository.')
    if key in ('F','Y','K','I'):
        return branch_action(app,root,url,key)
    if key=='L':
        return git.dispatch(app,'U')
    if key=='A':
        return git.dispatch(app,'M')
    if key=='T':
        output = git.execute(app,'status','Review branch and checkout',
                             [*git.GIT,'status','--short','--branch'],root,url,display=False)
        console.show_help('Git status | '+str(root),editor.clean(output))
        return
    names = sorted(set(names))
    status = inventory(root)
    if key!='P' and (not names or any(n not in status for n in names)):
        raise ValueError('Refresh the selection before continuing.')
    if key in ('D','U','M','V'):
        names = [n for n in names if status[n]!='  ']
        if not names:
            git.run_history.reason(app,'no-path-changes')
            raise ValueError('Checked files have no changes. C shows changed files.')
    def run(action,note,*args,write=False,guard=None):
        return git.execute(app,action,note,[*git.GIT,'--literal-pathspecs',*args],root,url,write,guard=guard)
    if key in ('V','H'):
        report = [status[n]+' '+n for n in names]
        if key=='H':
            report.append(run('preview','History of selected paths','log','-50','--oneline','--stat','--',*names))
        else:
            report.append('Unstaged changes (open untracked files to review their contents)')
            report.append(run('preview','Unstaged changes','diff','--no-ext-diff','--no-textconv','--',*names))
            report.append('Staged changes')
            report.append(run('index','Staged changes','diff','--cached','--no-ext-diff','--no-textconv','--',*names))
        if console.VT:
            console.show_help('Git / Selected paths',editor.clean('\n'.join(report)))
        return
    if any((root/n).is_dir() for n in names):
        raise ValueError('Submodules and directories require separate review.')
    if any(status[n] in CONFLICTS for n in names):
        raise ValueError('Resolve conflicts first.')
    if key=='U':
        staged = [n for n in names if status[n][0] not in (' ','?')]
        if not staged:
            raise ValueError('No staged changes selected.')
        run('index','Review paths to unstage','diff','--cached','--stat','--',*staged)
        if git.call(['git','rev-parse','--verify','HEAD'],root).returncode==0:
            run('unstage','Unstage selected paths while retaining working files','restore','--staged','--',*staged,write=True)
        else:
            branch = git.read(['git','symbolic-ref','HEAD'],root)
            if (not branch.startswith('refs/heads/') or git.call(['git','show-ref','--verify','--quiet',branch],root).returncode!=1
                    or any(status[n][0]!='A' for n in staged)):
                raise ValueError('Cannot verify the initial branch. Check HEAD before unstaging.')
            run('unstage','Unstage initial additions and keep files on disk','rm','--cached','--',*staged,write=True)
        run('status','Verify working files','status','--short','--',*staged)
        after = inventory(root)
        if any(after.get(n,'  ')[0] not in (' ','?') for n in staged):
            raise ValueError('Some paths are still staged. Review the index.')
    elif key=='D':
        targets = [n for n in names if status[n][1]!=' ']
        if not targets:
            raise ValueError('No unstaged changes selected.')
        run('preview','Preview selected files including deletions','add','--dry-run','--',*targets)
        run('stage','Stage selected paths','add','--',*targets,write=True)
        run('index','Verify selected index entries','diff','--cached','--stat','--',*targets)
        after = inventory(root)
        if any(after.get(n,'  ')[1]!=' ' for n in targets):
            raise ValueError('Some paths still have unstaged changes. Refresh and inspect the diff.')
    elif key=='M':
        ready = [n for n in names if staging_label(status[n])=='Staged']
        skipped = [n for n in names if status[n][1]!=' ']
        if not ready:
            git.run_history.reason(app,'empty')
            if any(staging_label(status[n])=='Partial' for n in names):
                raise ValueError('Partial staging. V reviews both diffs. S stages all edits in checked files.')
            raise ValueError('Checked files are unstaged. V reviews changes. S stages them, then M commits.')
        names = ready
        if skipped:
            print('Excluded unstaged or partial paths:',*skipped,sep='\n')
        reviewed = git.index_state(root)
        if reviewed is None:
            raise ValueError('Cannot inspect the index.')
        def verify():
            current = inventory(root)
            if reviewed!=git.index_state(root) or any(current.get(n)!=status[n] for n in names):
                raise ValueError('Changes since review. Review the selection again.')
        run('index','Review only selected staged paths','diff','--cached','--stat','--',*names)
        run('whitespace','Check selected staged paths','diff','--cached','--check','--',*names)
        prompt = vars(app).get('_commit_input')
        message = prompt(root,names,skipped) if prompt else app.edit('Commit selected files | subject and explanation').strip()
        if not message:
            raise Jump('BACK')
        run('commit','Commit selected paths only. Other staged files stay staged.',
            'commit','--only','-m',message,'--',*names,write=True,guard=verify)
        run('head','Verify commit and changed paths','show','--stat','--oneline','HEAD')
    elif key=='P':
        branch = git.read(['git','symbolic-ref','--short','HEAD'],root)
        print('Push publishes the entire branch, including earlier unpushed commits. Selection does not limit it.')
        upstream = 'refs/remotes/origin/'+branch
        known = git.call(['git','rev-parse','--verify',upstream],root).returncode==0
        run('preview','Outgoing relative to local origin tracking ref' if known else 'No tracking ref. Review branch history',
            'log','--oneline','--stat',upstream+'..HEAD' if known else 'HEAD')
        git.dispatch(app,'P')


def targets(files,current,key):
    if current.endswith('/'):
        return [n for n,status in files.items() if n.startswith(current)
                and (key=='H' or status!='  ')]
    return [current] if current else []


def quick_action(app,root,current,marked,key):
    try:
        if key in ('L','P','T','A','F','Y','K','I'):
            names = []
        else:
            names = sorted(marked) if marked else targets(inventory(root),current,key)
            if not names:
                return 'No matching changes.'
        operate(app,root,names,key)
        if key in ('M','A'):
            marked.intersection_update(n for n,s in inventory(root).items() if s!='  ')
        return str(vars(app).get('last_git_result') or 'Done')+' | Z latest log'
    except Jump as jump:
        if jump.args!=('BACK',):
            raise
        return str(vars(app).get('last_git_result') or 'Cancelled')+' | '+vars(app).get('last_git_reason','')+' | Z latest log'
    except (OSError,ValueError) as error:
        return str(error)+' | Z latest log'


def delete_files(app,root,names):
    """Delete only reviewed regular working files. Leave Git's index intact."""
    def snapshot(name):
        path = root/name
        if (Path(name).is_absolute() or '..' in path.relative_to(root).parts
                or '.git' in name.lower().split('/') or path.resolve()!=path
                or path.is_symlink() or not path.is_file()):
            raise ValueError('Select existing regular files only. No folders, links or missing paths.')
        info = path.stat()
        return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns

    count = 0
    try:
        with git.run_history.operation(app,'delete'):
            files = inventory(root)
            if not names or any(n not in files or files[n] in CONFLICTS for n in names):
                raise ValueError('Choose existing files. Resolve conflicts before deleting.')
            reviewed = {n:snapshot(n) for n in sorted(names)}
            print('Permanent deletion from',root,'| Untracked files and local edits may be lost.')
            for name in reviewed:
                print(files[name],name)
            label = f'Permanently delete {len(names)} file(s), including local edits? [y/N]'
            if console.VT:
                approved = app.ask(label,confirm=True)=='APPLY'
            else:
                approved = app.ask(label).strip().lower()=='y'
            if not approved:
                raise Jump('BACK')
            current = inventory(root)
            if any(current.get(n)!=files[n] or snapshot(n)!=state for n,state in reviewed.items()):
                raise ValueError('Selection changed. Review files again.')
            for name,state in reviewed.items():
                if snapshot(name)!=state:
                    raise ValueError('File changed during deletion.')
                (root/name).unlink()
                count += 1
                app._git_receipt['changed'] = True
        return f'Deleted {count} file(s). Index unchanged. S stages tracked deletions.'
    except Jump as jump:
        if jump.args!=('BACK',):
            raise
        return 'Delete cancelled. Files unchanged.'
    except (OSError,ValueError) as error:
        return f'Deleted {count} of {len(names)}. '+str(error)


def browser_bar():
    console.BARS['working_tree'] = {
        'File':[('Open','ENTER'),('New file','N'),('Delete files','DEL'),('Mark file or folder','SPACE'),
                ('Check all in view','+'),('Uncheck all','-'),('Up','B'),('Exit','X')],
        'Git':[('Stage','S'),('Unstage','U'),('Diff','V'),('History','H'),
               ('Commit selection','M'),('Commit all staged','A'),('Pull fast-forward','L'),
               ('Push branch','P'),('Sign-in and troubleshooting','D'),('Fetch origin','F'),('Incoming commits','K'),
               ('Fast-forward merge from origin','Y'),('List branches','I'),('Status','T'),('Manage remotes','E'),
               ('Browse local commits','J'),('Browse remote snapshot','O'),
               ('Review pending','REVIEW'),('More scopes','G')],
        'Logs':[('Latest Git run','Z'),('Run history','LOG')],
        'View':[('Changes only','C'),('Find path','/'),('Refresh','R')],
        'Navigate':console.NAV,
        'Help':[('Keyboard guide','GUIDE')]}
    return console.MenuBar('working_tree')


def actions(app,root,current,marked):
    while True:
        try:
            rows = [('F','>',('Current folder | ' if current.endswith('/') else 'Current file | ')+current)] if current else []
            rows.append(('S','>','Select or unmark changed files'))
            if marked:
                rows.append(('M','>',f'Marked files ({len(marked)})'))
            rows += [('A','>','All changes including untracked and deleted files'),
                     ('L','<','Pull branch | fast-forward only'),('T','?','Repository status'),
                     ('P','>','Push branch | all outgoing commits'),('B','<','Back')]
            if app.data.get('pending'):
                rows.insert(0,('Q','?','Review pending operation'))
            scope = app.menu('Git / Choose scope',rows)
            if scope=='Q':
                print(review_pending(app,root))
                continue
            if scope=='B':
                return
            if scope=='S':
                browse(app,str(root),marked,selecting=True)
                continue
            if scope in ('L','P','T'):
                operate(app,root,[],scope)
            else:
                paths = targets(inventory(root),current,'V') if scope=='F' else sorted(marked) if scope=='M' else [
                    n for n,s in inventory(root).items() if s!='  ']
                if not paths:
                    print('No changes.')
                    continue
                print(*paths,sep='\n')
                key = app.menu(f'{len(paths)} selected | review paths before applying',[
                    ('V','?','View staged and unstaged diff'),('D','+','Stage selection'),
                    ('U','<','Unstage selection'),('H','#','Recent history for selection'),
                    ('M','#','Commit only this selection after staging'),('B','<','Back')])
                if key=='B':
                    continue
                operate(app,root,paths,key)
                if key=='M':
                    marked.intersection_update(n for n,s in inventory(root).items() if s!='  ')
        except Jump as jump:
            if jump.args!=('BACK',):
                raise
            return
        except (ValueError,OSError) as error:
            print(error)


def new_path(root,prefix,leaf):
    parent = root/prefix
    if (not leaf or not leaf.isprintable() or leaf!=leaf.strip() or leaf.endswith('.')
            or leaf.lower()=='.git' or any(c in leaf for c in '/\\:*?"<>|')
            or PureWindowsPath(leaf).is_reserved()):
        raise ValueError('Enter a single valid filename without a folder or drive.')
    if (not parent.is_dir() or parent.resolve()!=parent or not parent.is_relative_to(root)
            or '..' in Path(prefix).parts or '.git' in [p.lower() for p in Path(prefix).parts]):
        raise ValueError('Choose a directory inside this checkout.')
    target = parent/leaf
    if os.path.lexists(target):
        raise ValueError('That name already exists. Open it with Enter or choose another name.')
    return target


def create_file(root,name,data):
    if len(data)>LIMIT:
        raise ValueError('Encoded file exceeds 1 MiB.')
    target = new_path(root,Path(name).parent,Path(name).name)
    # Exclusive creation also protects against a competing save since the prompt.
    with target.open('xb') as out:
        out.write(data)


def open_file(app,root,name,marked,*,new=False):
    original = b'' if new else checked(root,name).read_bytes()
    try:
        text,encode = decode(original)
    except ValueError:
        from repo_browser import text_view
        print('Unsupported for lossless editing. Preview only.')
        return text_view(name,original)
    buf = editor.Buffer(text,LIMIT)
    buf.pos = 0
    while True:
        state = 'New file' if new else inventory(root).get(name,'Ignored')
        title = '['+state+'] '+str(root/name)
        action = editor.code_view(title,name,buf,editable=True,git=True,saved=text,new_file=new)
        if not action:
            return
        changed = new or buf.text!=text
        if changed:
            try:
                answer = app.ask('Save '+str(root/name)+'? Y saves, Enter keeps editing')
            except Jump as jump:
                if jump.args!=('BACK',):
                    raise
                continue
            if answer.strip().upper() not in ('Y','YES'):
                continue
            try:
                data = encode(buf.text)
                if new:
                    create_file(root,name,data)
                    new = False
                else:
                    save(root,name,original,data)
            except (ValueError,OSError) as error:
                buf.message = str(error)
                print(error)
                buf.readonly = False
                continue
        if action=='GIT':
            actions(app,root,name,marked)
        elif action!='SAVE':
            key = {'STAGE':'D','UNSTAGE':'U','DIFF':'V','HISTORY':'H','COMMIT':'M'}[action]
            buf.message = quick_action(app,root,name,set(),key)
        if changed or action=='SAVE':
            return name


class BrowserDisplay:
    """Keep the grid mounted while selecting rows and reviewing local index changes."""
    def __init__(self):
        self.screen = ExitStack()
        self.previous = []
        self.output = sys.stdout

    def close(self):
        self.screen.close()
        self.previous = []

    @staticmethod
    def line(number,text):
        return f'\033[{number};1H{text}\033[K'

    def draw(self,title,lines,legend,hints,cursor,count,bar):
        if not self.previous:
            self.screen.enter_context(console.screen())
        rows = console.frame_rows(title,lines,legend,hints,cursor,count,bar,reserve=2)
        rows.extend(['',''])
        positioned = [self.line(i+1,value) for i,value in enumerate(rows)]
        if bar:
            bar.background = ''.join(positioned)
        updates = [value for i,value in enumerate(positioned)
                   if i>=len(self.previous) or value!=self.previous[i]]
        self.previous = positioned
        self.rows = rows
        self.focus_row = 3 + cursor % max(1,len(lines)-2)
        if updates:
            print(''.join(updates),file=self.output,end='',flush=True)

    @contextmanager
    def prompts(self,app,expanded=False,commit=False):
        if not console.VT:
            yield
            return
        # Keep the grid mounted. Move its lower border up for longer reviews.
        capture = StringIO()
        footer = 4
        if expanded:
            footer += min(15 if commit else 7,max(0,len(self.previous)-10))
        bottom = len(self.previous)-footer
        preview = self.previous[:bottom-1]
        if expanded and self.focus_row>=bottom-1:
            # Keep the highlighted path above the raised border.
            preview[-1] = self.line(bottom-1,self.rows[self.focus_row])
            self.previous[bottom-2] = preview[-1]
        preview.append(self.line(bottom,self.rows[-5]))
        if expanded:
            print(''.join(preview[-2:]),file=self.output,end='',flush=True)
        original = app.ask
        inherited = 'ask' not in vars(app) and hasattr(type(app),'ask')

        def ask(label,*,confirm=False):
            width = console.size()[0]
            history = []
            for line in editor.clean(capture.getvalue()).expandtabs(4).splitlines():
                history.extend(textwrap.wrap(line,width=width,replace_whitespace=False))
            capture.seek(0)
            capture.truncate()
            match = re.search(r'\bType (APPLY|REVIEWED|TRUST|SETUP)\b',label)
            completion = match.group(1) if match and not confirm else ''
            if completion:
                label += ' [Tab fills]'
            value = ""
            cursor = len(value)
            end = len(history)
            previous = []
            size = footer-2
            while True:
                page = history[max(0,end-size):end]
                page += ['']*(size-len(page))
                page.append(f'PgUp/PgDn review {end}/{len(history)} | Esc cancels')
                prefix = label+' > '
                line = prefix+value[:cursor]+'_'+value[cursor:]
                start = max(0,len(prefix)+cursor+1-width)
                page.append(line[start:start+width])
                first = len(self.previous)-footer+1
                print(''.join(self.line(first+i,text[:width]) for i,text in enumerate(page)
                              if not previous or previous[i]!=text),file=self.output,end='',flush=True)
                previous = page
                hit = console.key()
                if hit=='TAB' and completion and completion.startswith(value.upper()):
                    value = completion
                    cursor = len(value)
                    continue
                if confirm and hit=='ENTER' and not label.endswith('[y/N]'):
                    continue
                if confirm and hit.upper() in ('Y','N','BACK','ESC','ENTER'):
                    if hit.upper()=='Y':
                        return 'APPLY'
                    git.run_history.reason(app,'review-cancelled' if label.startswith('Commit now') else 'cancelled')
                    raise Jump('BACK')
                if hit in ('BACK','ESC'):
                    raise Jump('BACK')
                if hit=='ENTER':
                    return value.strip()
                if hit in ('PGUP','UP'):
                    end = max(min(size,len(history)),end-(size if hit=='PGUP' else 1))
                elif hit in ('PGDN','DOWN'):
                    end = min(len(history),end+(size if hit=='PGDN' else 1))
                elif hit=='HOME':
                    end = min(size,len(history))
                elif hit=='END':
                    end = len(history)
                elif hit=='BS' and cursor:
                    value = value[:cursor-1]+value[cursor:]
                    cursor -= 1
                elif hit=='DEL':
                    value = value[:cursor]+value[cursor+1:]
                elif len(hit)==1 and hit.isprintable() and not confirm and len(value)<32:
                    value = value[:cursor]+hit+value[cursor:]
                    cursor += 1

        def commit_input(root,names,excluded=()):
            import commit_editor
            capture.seek(0)
            capture.truncate()
            previous = []

            def render(*args):
                page = commit_editor.box(console.size()[0],footer,*args)
                page.extend(['']*(footer-len(page)))
                print(''.join(self.line(bottom+i+1,v) for i,v in enumerate(page)
                              if not previous or previous[i]!=v),file=self.output,end='',flush=True)
                previous[:] = page

            def assistant(root,names,summary):
                try:
                    with redirect_stdout(self.output):
                        print('\033[?25h',end='',flush=True)
                        return commit_editor.ai_draft(root,names,summary)
                except (Exception,KeyboardInterrupt):
                    return ''
                finally:
                    print('\033[?25l'+''.join(preview),file=self.output,end='',flush=True)
                    previous.clear()

            return commit_editor.compose(app,root,names,excluded,render,assistant)

        try:
            app.ask = ask
            app._commit_input = commit_input
            with redirect_stdout(capture):
                yield
        finally:
            if inherited:
                del app.ask
            else:
                app.ask = original
            del app._commit_input
            # Repaint only the displaced border and footer on return.
            del self.previous[-(footer+1):]


def browse(app,folder,marked=None,selecting=False,focus=None):
    display = BrowserDisplay()
    try:
        return browser_loop(app,folder,marked,selecting,focus,display)
    finally:
        display.close()


def browser_loop(app,folder,marked,selecting,focus,display):
    root = git.destination(folder)
    if marked is None:
        marked = set()
    prefix = query = ''
    if focus:
        parent,_,focus = focus.rpartition('/')
        prefix = parent+'/' if parent else ''
    bar = None if selecting else browser_bar()
    details = Details(root)
    notice = ''
    changes = selecting
    collapsed = set()
    cursor = 0
    while True:
        files = inventory(root)
        details.refresh()
        marked.intersection_update(files)
        nodes,groups,matching = file_tree(files,prefix,changes,query)
        if changes:
            items = []
            hidden = ''
            for name in sorted(nodes,key=tree_order):
                if hidden and name.startswith(hidden):
                    continue
                items.append(name)
                hidden = name if name in collapsed and not query else ''
        else:
            items = sorted(nodes,key=lambda n:(not n.endswith('/'),n.casefold()))
            if prefix and not query:
                items.insert(0,'..')
                nodes['..'] = '  '
        if focus:
            if focus in items:
                cursor = items.index(focus)
                notice = 'Selected '+focus+' | '+files.get(prefix+focus,'')
            else:
                notice = focus+' is outside the Git file list. Check ignore rules.'
        focus = None
        cursor = max(0,min(cursor,len(items)-1))
        page_info = {}
        while True:
            width,height = console.size()
            height = max(1,height-(4 if console.VT else 2))
            start = cursor//height*height
            header = row(width,'    State    XY  File / folder','Modified (local)','File owner','Last Git author')
            lines = [header]
            visible = items[start:start+height]
            if width>=64:
                paths = [n if changes or query else prefix+n for n in visible if n!=".."]
                page_info.update(details.rows([name for name in paths if name not in page_info]))
            for i,n in enumerate(visible,start):
                path = n if changes or query else prefix+n
                if n.endswith('/') and marked:
                    children = groups[n]
                    count = sum(child in marked for child in children)
                    flag = '[x]' if count and count==len(children) else '[-]' if count else '[ ]'
                else:
                    flag = '[x]' if path in marked else '[ ]'
                label = tree_label(n,collapsed if not query else ()) if changes else n
                line = row(width,f'{flag} {staging_label(nodes[n]):8} {nodes[n]}  {label}',*page_info.get(path,('-','-','-')))
                if n=='..':
                    line = '                 ..  (Parent folder)'[:width].ljust(width)
                if console.VT:
                    color = '30;106' if i==cursor else '91' if 'D' in nodes[n] else '92' if nodes[n] in ('??','A ') else '93' if nodes[n].strip() else ''
                    lines.append(console.paint(line,color) if color else line)
                else:
                    lines.append(('>' if i==cursor else ' ')+line)
            title = f'{root} / '+('Changes' if changes else prefix)+f' | {len(marked)} marked '+query
            hints = ['Enter Open','S Stage','U Unstage','M Commit','Z Last log','L Pull','P Push','D Sign-in','Space Mark',
                     '+ Check all','- Uncheck all','Del Delete','V Diff','N New file','C Changes','T Status','G Git','B Up','Q Exit']
            if selecting:
                hints = ['Space Mark','+ Check all','- Uncheck all','Enter Done','/ Find','B Back']
            if not items:
                lines.append('No matching files. B goes back.'.ljust(width))
            pending = app.data.get('pending') and not selecting
            if pending:
                hints[-1:] = ['Q Review pending','X Exit']
            legend = '[x] selected | ?? untracked  M modified  A added  D deleted | X index  Y worktree  * changed folder'
            message = notice or ('Q Review pending before writing | X Exit' if pending else
                                 'M commit checked staged files | Z latest log | Ctrl+G history | Pull and push affect the branch' if marked else
                                 'Space checks a file | M commit checked | A all staged | Z last log | Ctrl+G history')
            lines.extend([' '*width]*(height+1-len(lines)))
            lines.append(message[:width].ljust(width))
            if console.VT:
                display.draw(title,lines,legend,hints,cursor,max(1,len(items)),bar)
            else:
                print(title,*lines,legend,*hints,sep='\n')
            notice = ''
            k = console.key()
            if bar:
                k = bar.dispatch(k,console.key)
            k = k.upper()
            if k in ('+','-','CLEAR_MARKS'):
                marked.clear()
                if k=='+':
                    marked.update(matching)
                notice = f'{len(marked)} files marked | branch operations ignore marks'
                continue
            if k in (' ','SPACE') and items:
                name = items[cursor]
                if name=='..':
                    notice = 'Enter opens the parent folder.'
                    continue
                path = name if changes or query else prefix+name
                group = set(groups[name]) if name.endswith('/') else {path}
                if group.issubset(marked):
                    marked.difference_update(group)
                else:
                    marked.update(group)
                continue
            if not k:
                continue
            if k not in ('UP','DOWN','HOME','END','PGUP','PGDN'):
                break
            cursor = console.move(k,cursor,height,len(items))
        n = items[cursor] if items else ''
        if n=='..':
            if k=='ENTER':
                k = 'B'
            elif not marked and k in ('DEL','S','U','V','H'):
                notice = 'Select a file or folder first.'
                continue
            n = ''
        path = n if changes or query else prefix+n
        if selecting and k in ('ENTER','B','BACK','ESC'):
            return
        if selecting and k in ('C','G'):
            continue
        if not selecting and k=='DEL':
            with display.prompts(app,expanded=True):
                notice = delete_files(app,root,marked or ({path} if n and not n.endswith('/') else set()))
            continue
        if not selecting and k in ('Z','LOG'):
            try:
                notice = git.run_history.browse(app,latest=k=='Z') or ''
            except OSError:
                notice = 'Cannot access Git logs for this account.'
            except Jump as jump:
                if jump.args!=('BACK',):
                    raise
            display.previous = ['']*len(display.previous)
            continue
        if not selecting and k=='M' and not marked:
            notice = 'Nothing checked. Space checks a file, + checks all, A commits all staged files.'
            continue
        if not selecting and (k=='REVIEW' or (k=='Q' and pending)):
            try:
                with display.prompts(app):
                    notice = review_pending(app,root)
            except Jump as jump:
                if jump.args!=('BACK',):
                    raise
                notice = 'Pending review cancelled.'
            continue
        scope = marked
        if not marked and changes and query and n.endswith('/'):
            scope = set(groups[n])
        if not selecting and k in ('S','U','M','A','L','P'):
            with display.prompts(app,expanded=k not in ('S','U'),commit=k in ('M','A')):
                notice = quick_action(app,root,path if n else '',scope,'D' if k=='S' else k)
            continue
        if not selecting and k in ('D','E','J','O'):
            display.close()
            try:
                if git.destination(app.data['repos'][0][1])!=root:
                    raise ValueError('Checkout changed. Reopen the repository.')
                if k=='D':
                    from forge_providers import PROVIDERS
                    from provider_access import menu
                    url = git.origin(root)
                    if url!=app.data['repos'][0][0] or git.origin(root,push=True)!=url:
                        raise ValueError('Check fetch and push URLs in Manage remotes first.')
                    site = git.endpoint(url).hostname
                    provider = next((p for p in PROVIDERS if p.site==site),None)
                    if provider:
                        menu(app,provider.name,url,str(root))
                    else:
                        git.login(app,url)
                    notice = 'Sign-in closed. P reviews push, L reviews pull. No automatic retry.'
                else:
                    git.dispatch(app,k)
            except Jump as jump:
                if jump.args!=('BACK',):
                    raise
            except (OSError,ValueError) as error:
                notice = str(error)
            continue
        if k in ('V','H','T','F','Y','K','I','N','/','G') or (k=='ENTER' and n and not n.endswith('/')):
            display.close()
        if not selecting and k in ('V','H','T','F','Y','K','I'):
            notice = quick_action(app,root,path if n else '',scope,k)
            continue
        if k=='N' and not selecting:
            leaf = app.ask('New filename in '+str(root/prefix)+' (blank cancels)')
            if leaf:
                try:
                    new_path(root,prefix,leaf)
                    if open_file(app,root,prefix+leaf,marked,new=True):
                        changes,query,focus = False,'',leaf
                except (ValueError,OSError) as error:
                    print(error)
                    app.ask('Press Enter to return')
            continue
        if k in ('Q','X'):
            return
        if k in ('BACK','ESC','B'):
            if query:
                query = ''
            elif changes:
                changes = False
            elif prefix:
                prefix = prefix.rstrip('/').rpartition('/')[0]
                prefix += '/' if prefix else ''
            else:
                return
            cursor = 0
        elif k=='C':
            changes,cursor = not changes,0
        elif k=='/':
            query,cursor = app.ask('Partial file path across checkout'),0
        elif k=='G':
            actions(app,root,path if n else '',marked)
        elif n and k=='ENTER':
            if n.endswith('/'):
                if changes and not query:
                    collapsed.symmetric_difference_update([n])
                else:
                    prefix,cursor,changes,query = path,0,False,''
            elif 'D' in nodes[n] and not (root/path).exists():
                actions(app,root,path,marked)
            else:
                try:
                    if open_file(app,root,path,marked):
                        parent,_,focus = path.rpartition('/')
                        prefix = parent+'/' if parent else ''
                        changes,query = False,''
                except (ValueError,OSError) as error:
                    print(error)
                    app.ask('Press Enter to return')
