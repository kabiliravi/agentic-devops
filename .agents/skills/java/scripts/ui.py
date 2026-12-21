"""Portable menu, navigation, non-secret defaults and event viewer."""
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

TTY = sys.stdin.isatty() and sys.stdout.isatty()
VT = TTY and os.environ.get('TERM') != 'dumb'
if VT and os.name == 'nt':
    import ctypes
    k = ctypes.windll.kernel32
    mode = ctypes.c_ulong()
    h = k.GetStdHandle(-11)
    VT = bool(k.GetConsoleMode(h, ctypes.byref(mode)) and k.SetConsoleMode(h, mode.value | 4))
COLOR = VT and 'NO_COLOR' not in os.environ


def paint(text, code):
    return f'\033[{code}m{text}\033[0m' if COLOR else text


def key():
    if not TTY:
        return input('> ').strip().upper()
    if os.name == 'nt':
        import msvcrt
        c = msvcrt.getwch()
        if c in ('\0', '\xe0'):
            return dict(H='UP', P='DOWN', K='LEFT', M='RIGHT', I='PGUP', Q='PGDN',
                        G='HOME', O='END', S='DEL').get(msvcrt.getwch(), '')
    else:
        import termios
        import tty
        import select
        fd = sys.stdin.fileno()
        original = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            c = sys.stdin.read(1)
            if c == '\033' and select.select([fd], [], [], .06)[0]:
                seq = sys.stdin.read(2)
                if seq in ('[5', '[6', '[3'):
                    sys.stdin.read(1)
                return {'[A':'UP', '[B':'DOWN', '[C':'RIGHT', '[D':'LEFT', '[5':'PGUP',
                        '[6':'PGDN', '[H':'HOME', '[F':'END', '[3':'DEL'}.get(seq, '')
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, original)
    if c in ('\x03', '\x04'):
        raise KeyboardInterrupt
    return {'\r':'ENTER', '\n':'ENTER', '\t':'TAB', '\x1b':'BACK', '\x0b':'BACK',
            '\x07':'LOG', '\x15':'MAIN', '\x0f':'SERVICE', '\x12':'API',
            '\b':'BS', '\x7f':'BS'}.get(c, c)


class Jump(Exception):
    pass


def clear():
    print('\033[2J\033[H' if VT else '\n', end='')


class UI:
    def __init__(self, slug):
        self.home = Path.home() / '.local' / 'state' / 'skill-cli' / slug
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.state = self.home / 'defaults.json'
        try:
            self.data = json.loads(self.state.read_text('utf8'))
            if not isinstance(self.data, dict):
                self.data = {}
        except (OSError, ValueError):
            self.data = {}
        self.log = Path(tempfile.mkdtemp(prefix=slug + '-')) / 'events.log'
        self.trace = False
        self.api = None
        self.event('start')

    def remember(self, field, value):
        self.data[field] = value
        with tempfile.NamedTemporaryFile('w', dir=self.home, delete=False, encoding='utf8') as f:
            json.dump(self.data, f)
        os.replace(f.name, self.state)

    def event(self, code):
        from datetime import datetime
        if not re.fullmatch('[a-z_-]{1,48}', code):
            raise ValueError('Use fixed event codes')
        line = datetime.now().isoformat(timespec='seconds') + ' ' + code
        with self.log.open('a', encoding='utf8') as f:
            print(line, file=f)
        if self.trace:
            print(line)

    def nav(self, k):
        if k in ('LOG', '/logs'):
            self.viewer()
        elif k in ('API', '/api') and self.api:
            self.api()
        elif k in ('BACK', 'MAIN', 'SERVICE', '/back', '/home', '/service'):
            raise Jump(k)
        else:
            return False
        return True

    def ask(self, label, field=None, default='', secret=False):
        if secret and (field or default or not TTY):
            raise ValueError('Hidden input requires a terminal and no defaults')
        old = str(self.data.get(field, default)) if field else default
        prompt = paint(label + (f' [{old}]' if old else '') + ' > ', '1;36')
        buf = ''
        while True:
            if not TTY:
                buf = input(prompt)
                if self.nav(buf):
                    continue
                break
            print(prompt + ('' if secret else buf), end='', flush=True)
            while True:
                c = key()
                if c == 'ENTER':
                    print()
                    break
                if c in ('LOG', 'API', 'BACK', 'SERVICE', 'MAIN'):
                    print()
                    self.nav(c)
                    break
                if c == 'BS' and buf:
                    buf = buf[:-1]
                    if not secret:
                        print('\b \b', end='', flush=True)
                elif len(c) == 1 and c.isprintable():
                    buf += c
                    if not secret:
                        print(c, end='', flush=True)
            if c == 'ENTER':
                break
        value = buf if secret else buf.strip() or old
        if field and value:
            self.remember(field, value)
        return value

    def menu(self, title, actions, root=False, service=False):
        rows = list(actions)
        rows += [('V','🔎','Toggle concise trace')]
        if self.api:
            rows.append(('Ctrl+R','🧭','API explorer'))
        rows.append(('Z','📜','Logs (Ctrl+G)'))
        if not root:
            rows.append(('Esc','↩','Back (Ctrl+K)'))
            if service:
                rows.append(('Ctrl+O','🖥','Connected service'))
            rows.append(('Ctrl+U','🏠','Main menu'))
        rows.append(('X','🚪','Exit'))
        while True:
            print(paint('\n' + title, '1;36'))
            for shortcut, icon, label in rows:
                prefix = '  ' + icon + '\033[7G' if VT and 'utf' in sys.stdout.encoding.lower() else '  *   '
                print(prefix + paint(('[' + shortcut + ']').ljust(11), '1;33') + label)
            k = key().upper()
            if k == 'X':
                raise SystemExit
            if k == 'V':
                self.trace = not self.trace
                print('Trace', self.trace)
            elif k == 'Z':
                self.viewer()
            elif not self.nav(k) and k in {r[0] for r in actions}:
                return k

    def viewer(self):
        top = left = 0
        query = ''
        regex = case = False
        while True:
            lines = self.log.read_text('utf8').splitlines() if self.log.exists() else []
            cols, rows = shutil.get_terminal_size()
            w, n = max(8, cols-4), max(2, rows-7)
            top = min(max(0, top), max(0, len(lines)-n))
            left = min(max(0, left), max(0, max(map(len, lines), default=0)-w))
            try:
                pat = re.compile(query if regex else re.escape(query), 0 if case else re.I) if query else None
            except re.error:
                pat = None
            hits = [i for i, line in enumerate(lines) if pat and pat.search(line)]
            clear()
            print('Events', top+1 if lines else 0, '/', len(lines), str(self.log))
            print('+' + '-'*(w+1) + '+')
            for i in range(n):
                line = lines[top+i] if top+i < len(lines) else ''
                s = line[left:left+w].ljust(w)
                if top+i in hits:
                    s = paint(pat.sub(lambda m: paint(m[0], '30;103') + ('\033[44;97m' if COLOR else ''), s), '44;97')
                mark = '#' if i == round((n-1)*top/max(1,len(lines)-n)) else ':'
                print('|' + s + mark + '|')
            print('+' + '-'*(w+1) + '+')
            print('Arrows  PgUp/Dn  Tab next  / search  C case  R regex  D delete  Esc return')
            print('Case', case, 'Regex', regex, 'Matches', len(hits), query, 'Invalid regex' if query and not pat else '')
            c = key().upper()
            if c in ('BACK','Q','LOG','/BACK'):
                clear()
                return
            if c in ('SERVICE','MAIN'):
                raise Jump(c)
            top += {'UP':-1,'DOWN':1,'PGUP':-n,'PGDN':n,'HOME':-top,'END':len(lines)}.get(c,0)
            left += {'LEFT':-1,'RIGHT':1}.get(c,0)
            if c == 'TAB' and hits:
                top = next((h for h in hits if h > top), hits[0])
                left = max(0, pat.search(lines[top]).start()-5)
            if c == 'C':
                case = not case
            if c == 'R':
                regex = not regex
            if c == '/':
                query = input('Find > ')[:128]
                top = left = 0
                try:
                    pattern = re.compile(query if regex else re.escape(query), 0 if case else re.I)
                    top = next((i for i, line in enumerate(lines) if pattern.search(line)), 0)
                except re.error:
                    pass
            if c in ('D','DEL') and input('Permanently delete current log? Type DELETE > ') == 'DELETE':
                self.log.unlink(missing_ok=True)
                return
