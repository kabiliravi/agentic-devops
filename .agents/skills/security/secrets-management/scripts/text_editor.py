# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Private in-memory multiline input. F8 explicitly copies the buffer to the system clipboard."""
from contextlib import contextmanager
import os
import shutil
import sys
import unicodedata


def clean(text):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    return ''.join(c for c in text if c in '\n\t' or c.isprintable())


def columns(c):
    return 4 if c == '\t' else 0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in 'WF' else 1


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
        if len(key) == 1 and key.isprintable():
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
            while len(seq)<12 and select.select([fd],[],[],.05)[0]:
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
    x = sum(map(columns,buf.text[line_start:buf.pos]))
    top = max(0,min(y,max(top,y-h+1),len(lines)-h))
    left = max(0,min(x,max(left,x-w+1)))
    a,b = buf.bounds()
    strip = '\x1b[30;106m'
    reset = '\x1b[0m'
    output = [strip+clean(title).replace('\n',' ')[:cols-1]+reset]
    output.extend(row[:cols-1] for row in pane)
    offset = sum(len(v)+1 for v in lines[:top])
    for i in range(top,top+h):
        row = lines[i] if i<len(lines) else ''
        text = f'{i+1:5} ' if i<len(lines) else '      '
        col = 0
        for j,c in enumerate(row):
            width = columns(c)
            if col>=left+w:
                break
            if col>=left and col+width<=left+w:
                glyph = '    ' if c=='\t' else c
                text += '\x1b[97;44m'+glyph+reset if a<=offset+j<b else glyph
            elif col<left<col+width:
                text += ' '*(col+width-left)
            col += width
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
    hint = 'F8 Copy all  '+hint
    output.extend([status[:cols-1],strip+hint[:cols-1]+reset])
    rendered = '\x1b[H\x1b[2J'+'\r\n'.join(output)+f'\x1b[{y-top+2+len(pane)+int(bar is not None)};{7+x-left}H'
    if bar:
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
            if assistant and line in ('/h','/r','/c','/apply','/report','/sources','/agent','/test','/select','/login','/chat','/clear','/save','/load'):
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
        bar.groups = dict(bar.groups, File=[('Review request','\x0f'),('Cancel','\x18')], AI=[('Conversation','MODE_CHAT'),('Apply recommendation','MODE_APPLY'),('Save session report','MODE_REPORT'),('Sources: file or URL','MODE_SOURCES'),('Repair with agent','MODE_AGENT'),('Save conversation','MODE_SAVE'),
                                         ('Load conversation','MODE_LOAD'),('Change provider or model','MODE_SELECT'),
                                         ('Manage login','MODE_LOGIN'),('New conversation','MODE_CLEAR'),('Troubleshoot','MODE_H'),('Ground in guides','MODE_R'),
                                         ('Customize script or skill','MODE_C'),('Run local test','MODE_TEST'),
                                         ('Generate or refine','\x05')])
    bar.groups = dict(bar.groups, Edit=bar.groups['Edit']+[('Copy all to system clipboard','F8')])
    top = left = 0
    with ui.screen(), keyboard() as read:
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
                elif len(k)==1 and k.isprintable():
                    text += k
        try:
            sys.stdout.write('\x1b[?25h'+('\x1b[?2004h' if os.name!='nt' else ''))
            while True:
                top,left,height = draw(buf,title,top,left,bar=bar)
                buf.message = ''
                k = bar.dispatch(read(),read)
                if isinstance(k,tuple):
                    if k[1] is None:
                        buf.message = 'Paste too large'
                    else:
                        buf.insert(k[1])
                    continue
                if k == 'F8':
                    buf.message = ui.copy_system(buf.text)
                    continue
                if assistant and k in ('MODE_H','MODE_C','MODE_R','MODE_APPLY','MODE_REPORT','MODE_SOURCES','MODE_AGENT','MODE_TEST','MODE_CHAT','MODE_SAVE','MODE_LOAD','MODE_SELECT','MODE_LOGIN','MODE_CLEAR'):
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
