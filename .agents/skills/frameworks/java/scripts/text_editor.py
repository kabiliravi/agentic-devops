# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Private in-memory multiline input. F8 explicitly copies the buffer to the system clipboard."""
from contextlib import contextmanager
import os
import shutil
import sys
import unicodedata



from pathlib import Path
import re


LANGUAGES = {
    'Python':'py pyw pyi', 'JavaScript':'js jsx mjs cjs', 'TypeScript':'ts tsx',
    'C':'c h', 'C++':'cpp hpp cc cxx', 'C#':'cs', 'Java':'java', 'Go':'go',
    'Rust':'rs', 'Ruby':'rb', 'PHP':'php', 'Kotlin':'kt', 'Swift':'swift',
    'Shell':'sh bash zsh', 'PowerShell':'ps1 psm1 psd1', 'Batch':'bat cmd',
    'SQL':'sql', 'HTML':'html htm', 'XML':'xml svg', 'CSS':'css scss',
    'JSON':'json jsonc', 'YAML':'yml yaml', 'Terraform':'tf tfvars hcl',
    'Markdown':'md markdown', 'Config':'ini cfg toml properties env',
    'Git attributes':'gitattributes', 'Git ignore':'gitignore', 'Docker':'dockerfile',
}
WORDS = set("""if else elif for foreach in while do try catch finally except raise throw return yield
break continue switch case default import from as export package using namespace public private
protected static final void int float string char bool new this self super class interface extends
implements def function func fn let var const async await pass with lambda assert global nonlocal
and or not is true false null none match type struct enum mut use pub mod loop impl trait print
echo param begin end process select where join on order by group insert into update delete create
table values set run cmd entrypoint copy add workdir env expose arg label resource provider module
variable output data locals text auto eol lf crlf binary diff merge filter""".split())
TOKEN = re.compile(r"""(?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\x60[^\x60]*\x60)|(?P<word>[\w$-]+)|(?P<op>[=:+*/{}()\[\]<>!%])""")


def language(name):
    base = Path(name).name.lower()
    suffix = base.rsplit('.',1)[-1]
    return next((lang for lang,exts in LANGUAGES.items() if suffix in exts.split()),'Text')


def colors(line, lang):
    """Return styles by character position. Never interpret source as terminal markup."""
    styles = ['']*len(line)
    if lang == 'Text':
        return styles
    comment = '--' if lang=='SQL' else '//' if lang in (
        'JavaScript','TypeScript','C','C++','C#','Java','Go','Rust','Kotlin','Swift','JSON') else '#'
    import keyword
    pos = 0
    while pos < len(line):
        if line.startswith(comment,pos):
            styles[pos:] = ['90']*(len(line)-pos)
            break
        m = TOKEN.match(line,pos)
        if not m:
            pos += 1
            continue
        word = m.group()
        style = ''
        if m.lastgroup=='string':
            style = '92'
        elif m.lastgroup=='op':
            style = '96'
        elif word[0].isdigit():
            style = '93'
        elif (keyword.iskeyword(word) if lang=='Python' else word.lower() in WORDS):
            style = '95'
        elif word.startswith('$') or line.startswith(('(',':','='),m.end()):
            style = '94'
        styles[pos:m.end()] = [style]*len(word)
        pos = m.end()
    return styles


def code_view(title, name, buf, *, editable=False, git=False, working=False, saved=None, new_file=False):
    """Return an action to the caller, which owns file I/O and Git approvals."""
    try:
        import skill_ui as ui
    except ImportError:
        import ui
    buf.language = language(name)
    buf.editable = editable
    buf.git = git
    buf.working = working
    initial = buf.text if saved is None else saved
    buf.readonly = not new_file and buf.text==initial
    buf.action = ''
    if not (ui.VT and sys.stdin.isatty() and sys.stdout.isatty()):
        print(title,buf.language,'NEW FILE' if new_file else 'READ ONLY',buf.text,sep='\n')
        choices = ('E Edit ' if editable else '')+('S Stage U Unstage V Diff G Git ' if git else '')+('W Working copy ' if working else '')
        choice = 'E' if new_file else input(choices+'Q Back > ').upper() if choices else 'Q'
        if editable and choice=='E':
            value = _edit(title,buf.text,buf.limit,buf)
            if isinstance(value,str):
                buf.change(0,len(buf.text),value)
                return 'SAVE'
        if git and choice in ('S','U','V'):
            return {'S':'STAGE','U':'UNSTAGE','V':'DIFF'}[choice]
        return 'GIT' if git and choice=='G' else 'WORK' if working and choice=='W' else ''
    while True:
        buf.action = ''
        _edit(title,initial,buf.limit,buf)
        if buf.action!='READER':
            return buf.action
        with ui.screen():
            ui.reader(title,buf.text.expandtabs(4).splitlines() or ['(empty)'],ui.key,copy_text=buf.text)


def code_key(buf,k):
    if buf.working and k in ('w','W','e','E','WORK'):
        buf.action = 'WORK'
        return 'leave'
    if buf.git and isinstance(k,str):
        if buf.readonly:
            k = {'S':'STAGE','U':'UNSTAGE','V':'DIFF'}.get(k.upper(),k)
        if k in ('STAGE','UNSTAGE','DIFF','HISTORY','COMMIT'):
            buf.action = k
            return 'leave'
    if buf.git and (k in ('GIT','\x07') or (buf.readonly and k in ('g','G'))):
        buf.action = 'GIT'
        return 'leave'
    if buf.readonly:
        if buf.editable and k in ('e','E','EDIT'):
            buf.readonly = False
        elif k in ('r','R','READER'):
            buf.action = 'READER'
            return 'leave'
        elif k in ('q','Q','ESC','\x1b','\x18','\x03'):
            return 'leave'
        elif k in ('UP','DOWN','LEFT','RIGHT','PGUP','PGDN','HOME','END','F8','\x17','\x0c','\x0e'):
            return k
        elif k=='/':
            return '\x17'
        elif k=='\t':
            return '\x0e'
        return ''
    if k in ('DUPLICATE','INDENT','OUTDENT'):
        a,b = buf.bounds()
        start = buf.text.rfind('\n',0,a)+1
        end = buf.text.find('\n',max(a,b-1))
        if end<0:
            end = len(buf.text)
        block = buf.text[start:end]
        if k=='DUPLICATE':
            buf.change(end,end,'\n'+block)
        else:
            lines = block.split('\n')
            if k=='INDENT':
                lines = ['    '+line for line in lines]
            else:
                lines = [re.sub(r'^(?:\t| {1,4})','',line) for line in lines]
            buf.change(start,end,'\n'.join(lines))
        return ''
    if k in ('\x13','\x0f'):
        buf.action = 'SAVE'
        return 'leave'
    if k in ('\x05','READER','EDIT'):
        return ''
    if k in ('\r','\n'):
        prefix = buf.text[buf.text.rfind('\n',0,buf.pos)+1:buf.pos]
        indent = re.match(r'[ \t]*',prefix).group()
        if prefix.rstrip().endswith(('{',':','[')):
            indent += '    '
        buf.insert('\n'+indent)
        return ''
    return k


def clean(text):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    return ''.join(c for c in text if c in '\n\t\u200c\u200d' or c.isprintable())


def columns(c):
    return 4 if c == '\t' else 0 if c in '\u200b\u200c\u200d' or unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in 'WF' else 1


class Buffer:
    def __init__(self, initial='', limit=24000):
        self.limit = limit
        self.text = clean(initial)
        if len(self.text) > limit:
            raise ValueError('Input exceeds editor limit.')
        self.pos = len(self.text)
        self.anchor = self.goal = None
        self.undo, self.redo = [], []
        self.clip = self.query = self.message = ''
        self.typing = False

    def bounds(self):
        return sorted((self.pos, self.pos if self.anchor is None else self.anchor))

    def change(self, start, end, value, typing=False):
        if len(self.text) + len(value) - (end-start) > self.limit:
            self.message = 'Limit reached. Edit or shorten the text.'
            return
        if not (typing and self.typing):
            self.undo.append((self.text, self.pos))
            del self.undo[:-80]
        self.redo.clear()
        self.typing = typing
        self.text = self.text[:start] + value + self.text[end:]
        self.pos = start + len(value)
        self.goal = self.anchor = None

    def insert(self, value, typing=False):
        self.change(*self.bounds(), clean(value), typing)

    def find(self, query):
        if not query:
            return
        self.query = query
        start = self.text.find(query, self.pos)
        if start < 0:
            start = self.text.find(query)
        if start < 0:
            self.message = 'No match'
            return
        self.anchor, self.pos = start, start + len(query)

    def press(self, key, height=10):
        t, p = self.text, self.pos
        start = t.rfind('\n', 0, p)+1
        end = t.find('\n', p)
        end = len(t) if end < 0 else end
        a, b = self.bounds()
        if key not in ('UP', 'DOWN', 'PGUP', 'PGDN'):
            self.goal = None
        if len(key) == 1 and (key.isprintable() or key in '\u200c\u200d'):
            self.insert(key, True)
            return
        self.typing = False
        if key in ('UP', 'DOWN', 'PGUP', 'PGDN'):
            lines = t.split('\n')
            line = t.count('\n', 0, p)
            if self.goal is None:
                self.goal = p-start
            delta = {'UP':-1, 'DOWN':1, 'PGUP':-height, 'PGDN':height}[key]
            y = min(len(lines)-1, max(0, line+delta))
            self.pos = sum(len(row)+1 for row in lines[:y]) + min(len(lines[y]), self.goal)
        elif key in ('HOME', 'END', 'LEFT', 'RIGHT'):
            self.pos = {'HOME':start, 'END':end, 'LEFT':max(0,p-1), 'RIGHT':min(len(t),p+1)}[key]
        elif key in ('BS', 'DEL'):
            if a == b:
                a, b = (max(0,p-1),p) if key == 'BS' else (p,min(len(t),p+1))
            if a != b:
                self.change(a,b,'')
        elif key in ('ENTER', 'TAB'):
            self.insert('\n' if key == 'ENTER' else '\t')
        elif key == '\x14':
            self.anchor = p if self.anchor is None else None
        elif key == '\x01':
            self.anchor, self.pos = 0, len(t)
        elif key in ('\x0b','\x19'):
            if a == b:
                a,b = start,min(len(t),end+1)
            self.clip = t[a:b]
            if key == '\x0b':
                self.change(a,b,'')
            self.anchor = None
        elif key == '\x15':
            self.insert(self.clip)
        elif key in ('\x1a','\x12'):
            src,dst = (self.undo,self.redo) if key == '\x1a' else (self.redo,self.undo)
            if src:
                dst.append((t,p))
                self.text,self.pos = src.pop()
                self.anchor = None
        elif key == '\x0e':
            self.find(self.query)


@contextmanager
def keyboard():
    try:
        import skill_ui as ui
    except ImportError:
        import ui
    if os.name == 'nt':
        import msvcrt
        def read():
            c = msvcrt.getwch()
            if c=='\x1b':
                return ui.windows_escape(msvcrt,'ESC')
            if c in ('\0','\xe0'):
                scan = msvcrt.getwch()
                return dict(H='UP',P='DOWN',K='LEFT',M='RIGHT',G='HOME',O='END',
                            I='PGUP',Q='PGDN',S='DEL').get(scan,ui.win_key(scan))
            if 0xd800 <= ord(c) <= 0xdbff:
                return (c+msvcrt.getwch()).encode('utf-16','surrogatepass').decode('utf-16','replace')
            return c
        yield read
        return
    import select
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    def char():
        value = os.read(fd,1)
        if not value:
            raise EOFError
        return value
    def read():
        c = char()
        if c == b'\x1b':
            seq = b''
            while len(seq)<32 and select.select([fd],[],[],.05)[0]:
                seq += char()
                if len(seq)==1 and seq.isalpha() and seq!=b"O":
                    break
                if len(seq)>1 and (seq[-1:].isalpha() or seq.endswith(b'~')):
                    break
            if seq == b'[200~':
                data = bytearray()
                tail = b''
                while not tail.endswith(b'\x1b[201~'):
                    v = char()
                    tail = tail[-5:] + v
                    if len(data) <= 1048582:
                        data.extend(v)
                return ('paste',data[:-6].decode('utf8','replace') if len(data)<=1048582 else None)
            return {b'[A':'UP', b'[B':'DOWN', b'[C':'RIGHT', b'[D':'LEFT', b'[H':'HOME',
                    b'[F':'END', b'OH':'HOME', b'OF':'END', b'[1~':'HOME', b'[4~':'END',
                    b'[3~':'DEL', b'[5~':'PGUP', b'[6~':'PGDN'}.get(seq,ui.escape_key(seq.decode('ascii','ignore')) if seq else 'ESC')
        if c[0] >= 192:
            for _ in range(1 if c[0]<224 else 2 if c[0]<240 else 3):
                c += char()
        return c.decode('utf8','replace')
    try:
        tty.setraw(fd)
        yield read
    finally:
        termios.tcsetattr(fd,termios.TCSANOW,old)


def draw(buf,title,top,left,notice='',bar=None):
    try:
        import skill_ui as ui
    except ImportError:
        import ui
    cols,rows = shutil.get_terminal_size()
    w,h = max(4,cols-9),max(1,rows-5)
    pane = []
    if getattr(bar, 'reply', '') and rows >= 12:
        import textwrap
        count = min(rows//3, 12)
        for line in clean(bar.reply[-3500:]).splitlines():
            pane.extend(textwrap.wrap(line,width=max(10,cols-3)) or [''])
        pane = ['Assistant | F10 then A > Conversation or Repair with agent'] + pane[-count:]
        h -= len(pane)
    lines = buf.text.split('\n')
    y = buf.text.count('\n',0,buf.pos)
    line_start = buf.text.rfind('\n',0,buf.pos)+1
    current_row, indices = ui.visual_layout(lines[y])
    caret = ui.visual_caret(lines[y],indices,buf.pos-line_start)
    x = sum(map(columns,current_row[:caret]))
    top = max(0,min(y,max(top,y-h+1),len(lines)-h))
    left = max(0,min(x,max(left,x-w+1)))
    a,b = buf.bounds()
    strip = '\x1b[30;106m'
    reset = '\x1b[0m'
    if hasattr(buf,'language'):
        title = ('READ ONLY' if buf.readonly else 'EDIT')+' | '+buf.language+' | '+title
    output = [strip+ui.visual(clean(title)).replace('\n',' ')[:cols-1]+reset]
    output.extend(ui.visual(row[:cols-1]) for row in pane)
    offset = sum(len(v)+1 for v in lines[:top])
    for i in range(top,top+h):
        row = lines[i] if i<len(lines) else ''
        text = f'{i+1:5} ' if i<len(lines) else '      '
        col = 0
        styles = colors(row[:left+w+1],buf.language) if hasattr(buf,'language') else []
        current = ''
        shown, order = (current_row,indices) if i==y else ui.visual_layout(row)
        for j,c in zip(order,shown):
            width = columns(c)
            if col>=left+w:
                break
            if col>=left and col+width<=left+w:
                glyph = '    ' if c=='\t' else c
                style = '97;44' if a<=offset+j<b else styles[j] if j<len(styles) else ''
                if style!=current:
                    text += '\x1b['+(style or '0')+'m'
                    current = style
                text += glyph
            elif col<left<col+width:
                text += ' '*(col+width-left)
            col += width
        if current:
            text += reset
        offset += len(row)+1
        marker = '#' if i-top==round((h-1)*y/max(1,len(lines)-1)) else '|'
        output.append(text+f'\x1b[{max(1,cols-1)}G'+marker)
    status = notice or buf.message or f'Ln {y+1}/{len(lines)} Col {x+1}  {len(buf.text)}/{buf.limit}  Selected {b-a}'
    if bar:
        output.insert(0,strip+bar.caption(cols-1)+reset)
    hint = '  '.join((bar.shortcut(name,code) if bar else key)+' '+label for name,code,key,label in [
        ('Generate or refine','\x05','F4','AI'),('Accept','\x0f','^O','Accept'),('Cancel','\x18','^X','Cancel'),
        ('Find','\x17','^W','Find'),('Undo','\x1a','^Z','Undo'),('Redo','\x12','^R','Redo')])
    if getattr(bar,'assistant',False):
        hint = bar.shortcut('Accept','\x0f')+' Review request   S Send / E Edit on review   F10 or Ctrl+] Menu'
    if hasattr(buf,'language'):
        hint = ('E Edit  ' if buf.editable else 'W Working copy  ' if buf.working else '')+'/ Find  Tab Next  R Reader  Q Back' if buf.readonly else '^S Save  ^X Cancel  ^W Find  ^Z Undo  ^R Redo'
        if buf.git:
            hint = 'E Edit  S Stage  U Unstage  V Diff  G Git  / Find  Q Back' if buf.readonly else '^G Git  '+hint
    hint = 'F6 Mark  Ctrl+C/F7 Copy  F8 Copy all  '+hint
    output.extend([ui.visual(status[:cols-1]),strip+hint[:cols-1]+reset])
    rendered = '\x1b[H\x1b[2J'+'\r\n'.join(output)+f'\x1b[{y-top+2+len(pane)+int(bar is not None)};{7+x-left}H'
    if bar:
        bar.first_text_row = 3+len(pane)
        bar.background = rendered
    sys.stdout.write(rendered)
    sys.stdout.flush()
    return top,left,h


_AI = object()


def assist(buf, title):
    import skill_ai
    start, end = buf.bounds()
    if start == end:
        start, end = 0, len(buf.text)
    try:
        print("AI editor |", title, "|", end-start, "characters. Only send approved, nonsecret text.")
        ui = skill_ai.help_ui()
        interactive = ui.VT and sys.stdin.isatty() and sys.stdout.isatty()
        instruction = ((edit("Generate or refine | "+skill_ai.profile_label()+" | Ctrl+O review",limit=2000) or "")
                       if interactive else input("Generate or refine how? Enter cancels > ")).strip()
        if not instruction:
            return
        proposal = skill_ai.run("editor", None, composition=(instruction, buf.text[start:end]))
        if not proposal:
            input("No text applied. Enter returns to editor.")
            return
        proposal = clean(proposal)
        skill_ai.help_ui().show_help("AI suggestion | Q returns to decision",proposal)
        choice = (ui.menu_key("Apply suggestion?",[("R",">","Replace selection or text"),("A",">","Append"),("D","<","Discard")],ui.key,"D")
                  if interactive else input("R replace selection or whole draft, A append at end, Enter discard > ").strip().upper())
        if choice == "R":
            buf.change(start,end,proposal)
        elif choice == "A":
            buf.change(len(buf.text),len(buf.text),("\n" if buf.text else "")+proposal)
    except (KeyboardInterrupt, EOFError):
        buf.message = "AI cancelled"
    except Exception:
        buf.message = "AI unavailable. Check provider settings. Original kept."
        print(buf.message)


def edit(title, initial='', limit=24000, *, assistant=False):
    try:
        import skill_ui as ui
    except ImportError:
        import ui
    if ui.VT and sys.stdin.isatty() and sys.stdout.isatty():
        with ui.screen():
            return edit_loop(title,initial,limit,assistant)
    return edit_loop(title,initial,limit,assistant)


def edit_loop(title,initial,limit,assistant):
    previous = assistant.get('buffer') if isinstance(assistant,dict) else None
    buf = previous if previous is not None and previous.text==initial else Buffer(initial,limit)
    if isinstance(assistant,dict):
        assistant['buffer'] = buf
    while True:
        value = _edit(title,initial,limit,buf,assistant)
        if value is not _AI:
            return value
        assist(buf,title)


def _edit(title,initial,limit,buf,assistant=False):
    """Ctrl+O returns text to the caller. Cancel returns None, distinct from empty input."""
    try:
        import skill_ui as ui
    except ImportError:
        import ui
    if not (ui.VT and sys.stdin.isatty() and sys.stdout.isatty()):
        print(title, '| . accepts, /ai assists, /cancel cancels. Type lines to replace.')
        if assistant:
            print("/h troubleshoot | /r guides | /c customize | /test run a local test | /agent repair | /apply recommendation | /report Markdown | /sources attach")
        if buf.text:
            print(buf.text)
        lines = []
        while True:
            line = input('| ')
            if assistant and line in ('/h','/r','/c','/apply','/report','/latest','/sources','/agent','/test','/select','/login','/chat','/clear','/save','/load'):
                return line[1:].upper(), clean('\n'.join(lines)) if lines else buf.text
            if line == '/cancel':
                return None
            if line == '/ai':
                if lines:
                    buf.change(0,len(buf.text),clean('\n'.join(lines)))
                return _AI
            if line == '.':
                return clean('\n'.join(lines)) if lines else buf.text
            lines.append(line)
            if sum(len(v)+1 for v in lines)>limit+1:
                raise ValueError('Editor limit exceeded.')
    bar=ui.MenuBar('editor')
    if assistant:
        bar.assistant = True
        bar.reply = assistant.get('reply','') if isinstance(assistant,dict) else ''
        bar.groups = dict(bar.groups, File=[('Review request','\x0f'),('Cancel','\x18')], AI=[('Conversation','MODE_CHAT'),('Apply recommendation','MODE_APPLY'),('Save session report','MODE_REPORT'),('Review latest report','MODE_LATEST'),('Sources: file or URL','MODE_SOURCES'),('Repair with agent','MODE_AGENT'),('Save conversation','MODE_SAVE'),
                                         ('Load conversation','MODE_LOAD'),('Change provider or model','MODE_SELECT'),
                                         ('Manage login','MODE_LOGIN'),('New conversation','MODE_CLEAR'),('Troubleshoot','MODE_H'),('Ground in guides','MODE_R'),
                                         ('Customize script or skill','MODE_C'),('Run local test','MODE_TEST'),
                                         ('Generate or refine','\x05')])
    bar.groups = dict(bar.groups, Edit=bar.groups['Edit']+[('Mark selection','F6'),('Copy selection','F7'),('Copy all to system clipboard','F8')])
    code = hasattr(buf,'language')
    if code:
        bar.groups = dict(bar.groups)
        bar.groups.pop('AI',None)
        actions = [('Edit working file','EDIT'),('Save','\x13')] if buf.editable else []
        if buf.working:
            actions.append(('Open working copy','WORK'))
        bar.groups['File'] = actions+[('Read-only search viewer','READER'),('Back','\x18')]
        if buf.editable:
            bar.groups['Edit'] = bar.groups['Edit']+[
                ('Duplicate lines','DUPLICATE'),('Indent lines','INDENT'),('Unindent lines','OUTDENT')]
            bar.groups['Search'] = bar.groups['Search']+[('Replace all','REPLACE_ALL')]
        if buf.git:
            bar.groups['Git'] = [('Stage file','STAGE'),('Unstage file','UNSTAGE'),
                                 ('View diff','DIFF'),('File history','HISTORY'),
                                 ('Commit this staged file','COMMIT'),('More scopes and push','GIT')]
    top = left = 0
    dragging = marking = False
    with ui.screen(), ui.mouse_tracking(), keyboard() as read:
        def prompt(label):
            text = ''
            while True:
                draw(buf,title,top,left,label+text,bar)
                k = read()
                if k in ('ESC','\x1b','\x18'):
                    return None
                if k in ('\n','\r'):
                    return text
                if k in ('\x08','\x7f'):
                    text = text[:-1]
                elif isinstance(k,tuple):
                    text += clean(k[1] or '').split('\n')[0][:256]
                elif len(k)==1 and ui.printable(k):
                    text += k
        try:
            sys.stdout.write('\x1b[?25h'+('\x1b[?2004h' if os.name!='nt' else ''))
            while True:
                top,left,height = draw(buf,title,top,left,bar=bar)
                buf.message = ''
                k = bar.dispatch(ui.text_key(read),read)
                mouse = ui.pointer(k)
                if mouse:
                    kind,x,y = mouse
                    row = y-bar.first_text_row
                    if kind=='DOWN':
                        dragging = 0<=row<height and x>=7
                    if dragging:
                        lines = buf.text.split('\n')
                        index = min(len(lines)-1,top+min(height-1,max(0,row)))
                        offset = sum(len(line)+1 for line in lines[:index])
                        cell = 0
                        shown, order = ui.visual_layout(lines[index])
                        start = offset
                        for char in shown:
                            cell += columns(char)
                            if cell>left+max(0,x-7):
                                break
                            offset += 1
                        buf.pos = start+order[offset-start] if offset-start<len(order) else offset
                        buf.goal = None
                        buf.typing = False
                        if kind=='DOWN':
                            buf.anchor = offset
                            marking = False
                        if kind=='UP':
                            dragging = False
                            if buf.anchor==offset:
                                buf.anchor = None
                    continue
                if k=='F6':
                    marking = not marking
                    buf.anchor = buf.pos if marking else None
                    buf.message = 'Move with arrows, F7 copies' if marking else ''
                    continue
                if k=='\x16' and os.name=='nt':
                    if not getattr(buf,'readonly',False):
                        pasted = ui.paste_system()
                        if pasted is None:
                            buf.message = 'No clipboard text available'
                        elif pasted:
                            buf.insert(pasted)
                    continue
                if k in ('F7','\x03'):
                    a,b = buf.bounds()
                    buf.message = ui.copy_system(buf.text[a:b]) if a!=b else 'Drag or press F6 then move to select'
                    continue
                if isinstance(k,str) and k.startswith('SHIFT+'):
                    if buf.anchor is None:
                        buf.anchor = buf.pos
                    k = k[6:]
                elif k in ('LEFT','RIGHT','UP','DOWN','HOME','END','PGUP','PGDN') and not marking:
                    buf.anchor = None
                if k=='\x14':
                    marking = buf.anchor is None
                if buf.anchor is None and k!='\x14':
                    marking = False
                if code:
                    k = code_key(buf,k)
                    if k=='leave':
                        return None
                    if not k:
                        continue
                if isinstance(k,tuple):
                    if k[1] is None:
                        buf.message = 'Paste too large'
                    else:
                        buf.insert(k[1])
                    continue
                if k == 'F8':
                    buf.message = ui.copy_system(buf.text)
                    continue
                if assistant and k in ('MODE_H','MODE_C','MODE_R','MODE_APPLY','MODE_REPORT','MODE_LATEST','MODE_SOURCES','MODE_AGENT','MODE_TEST','MODE_CHAT','MODE_SAVE','MODE_LOAD','MODE_SELECT','MODE_LOGIN','MODE_CLEAR'):
                    return k[5:], buf.text
                if k == '\x05':
                    return _AI
                if k == '\x0f':
                    return buf.text
                if k in ('ESC','\x1b','\x18','\x03'):
                    if buf.text==initial or (prompt('Discard changes? Type y and Enter: ') or '').lower()=='y':
                        return None
                    continue
                if k=='\x07':
                    draw(buf,title,top,left,'Arrows, Home/End, PgUp/Dn. ^ = Ctrl. ^L Go to line. Any key returns.')
                    read()
                elif k=='REPLACE_ALL':
                    query = prompt('Find all: ')
                    if query:
                        count = buf.text.count(query)
                        replacement = prompt(f'Replace {count} matches with: ')
                        if replacement is not None and count:
                            if len(buf.text)+count*(len(replacement)-len(query))>buf.limit:
                                buf.message = 'Replacement exceeds the editor limit.'
                            else:
                                buf.change(0,len(buf.text),buf.text.replace(query,replacement))
                elif k=='\x0c':
                    line = prompt('Line: ')
                    if line and line.isdecimal() and len(line)<8:
                        buf.pos = sum(len(v)+1 for v in buf.text.split('\n')[:max(0,int(line)-1)])
                        buf.pos = min(len(buf.text),buf.pos)
                        buf.anchor = None
                elif k in ('\x17','\x1c'):
                    query = prompt('Find: ')
                    if query:
                        buf.find(query)
                        if k=='\x1c' and buf.anchor is not None and not buf.message:
                            replacement = prompt('Replace match with: ')
                            if replacement is not None:
                                buf.insert(replacement)
                else:
                    buf.press({'\x08':'BS','\x7f':'BS','\r':'ENTER','\n':'ENTER','\t':'TAB'}.get(k,k),height)
        finally:
            if os.name!='nt':
                sys.stdout.write('\x1b[?2004l')
            sys.stdout.flush()
