"""Portable menu, navigation, non-secret defaults and event viewer."""
import json
import unicodedata
from functools import lru_cache
from datetime import datetime, timezone
import secrets
from contextlib import contextmanager, nullcontext
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

TTY = sys.stdin.isatty() and sys.stdout.isatty()
VT = TTY and (os.name == 'nt' or os.environ.get('TERM') != 'dumb')
if VT and os.name == 'nt':
    import ctypes
    k = ctypes.windll.kernel32
    mode = ctypes.c_ulong()
    import msvcrt
    h = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdout.fileno()))
    VT = bool(k.GetConsoleMode(h, ctypes.byref(mode)) and k.SetConsoleMode(h, mode.value | 4))
COLOR = VT and 'NO_COLOR' not in os.environ


def paint(text, code):
    return f'\033[{code}m{text}\033[0m' if COLOR else text


def key():
    if not TTY:
        return input('> ').strip().upper() or 'ENTER'
    if os.name == 'nt':
        import msvcrt
        c = msvcrt.getwch()
        if c == '\x1b':
            return windows_escape(msvcrt,'BACK')
        if c in ('\0', '\xe0'):
            scan = msvcrt.getwch()
            return dict(H='UP', P='DOWN', K='LEFT', M='RIGHT', I='PGUP', Q='PGDN',
                        G='HOME', O='END', S='DEL').get(scan, win_key(scan))
    else:
        import termios
        import tty
        import select
        fd = sys.stdin.fileno()
        original = termios.tcgetattr(fd)
        try:
            tty.setraw(fd, termios.TCSANOW)
            c = os.read(fd, 1).decode('latin1')
            if c == '\033' and select.select([fd], [], [], .06)[0]:
                seq = ''
                while len(seq) < 32 and select.select([fd], [], [], .06)[0]:
                    seq += os.read(fd, 1).decode('latin1')
                    if len(seq)==1 and seq.isalpha() and seq!='O':
                        break
                    if len(seq) >= 2 and (seq[-1].isalpha() or seq[-1] == '~'):
                        break
                seq = seq.rstrip('~')
                return {'[A':'UP', '[B':'DOWN', '[C':'RIGHT', '[D':'LEFT', '[5':'PGUP',
                        '[6':'PGDN', '[H':'HOME', '[F':'END', '[3':'DEL'}.get(seq, escape_key(seq))
            if ord(c) >= 192:
                c = (c.encode('latin1') + os.read(fd, 1 if ord(c) < 224 else 2 if ord(c) < 240 else 3)).decode('utf8', 'replace')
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


def help_root():
    here = Path(__file__).resolve().parent
    if here.name == 'common':
        return here
    return next((p/'common' for p in here.parents if p.name=='skills' and (p/'common').is_dir()), here)


def help_text(path):
    try:
        if path.is_file() and path.resolve()==path and path.stat().st_size<=524288:
            return path.read_text('utf-8-sig')
    except (OSError, UnicodeError):
        pass
    return ''


def show_help(title, text, read=None, inside=False, *, path=None, assistant=None):
    """Read-only viewer. Only explicit A opens an optional troubleshooting session."""
    import textwrap
    clean = lambda s: ''.join(c if printable(c) else ' ' for c in s)
    title = clean(title)
    width = max(20, size()[0]-2)
    lines = []
    for raw in text.splitlines():
        line = re.sub(r'\[([^]]+)\]\((https?://[^)]+)\)', r'\1 \2', clean(raw))
        lines.extend(textwrap.wrap(line, width, break_long_words=False, break_on_hyphens=False) or [''])
    if not VT:
        print(title + ' | READ ONLY', *lines, sep='\n')
        if assistant and TTY and input('A Ask AI | Enter back > ').strip().upper() in ('A','@'):
            assistant(0)
        return
    with nullcontext() if inside else screen():
        try:
            reader(title, lines or ['No additional help available.'], read or key,copy_text=text,path=path,assistant=assistant)
        except Jump:
            pass


def provider_help(code='', read=None):
    text = help_text(help_root()/'README.md')
    if not text:
        text = help_text(Path(__file__).resolve().with_name('provider-help.md'))
    if code:
        section = text.partition('## Menu controls')[0].partition('### [' + code + '] ')[2].split('\n### ', 1)[0]
        if section:
            text = section + '\n\n' + text.partition('## Credential safety and troubleshooting')[2].split('## Provider setup')[0]
    if not text:
        from skill_ai import PROVIDERS
        text = '\n'.join(f'[{k}] {v[0]} | '+('Local server settings' if k=='L' else 'https://'+v[-1])
                         for k,v in PROVIDERS.items() if not code or k==code)
    show_help('AI credentials ' + code, text, read)


def menu_help(title, row, folder=None, read=None, inside=False):
    shortcut, _, label = row
    if title == 'AI providers' and shortcut != 'X':
        provider_help(shortcut, read)
        return
    if folder is None:
        folder = Path(sys.argv[0]).resolve().parent.parent
    elif isinstance(folder, str):
        folder = next((p.parent for p in help_root().parent.rglob('SKILL.md')
                       if p.parent.name == folder), None) if help_root().name=='common' else None
        if folder is None:
            folder = Path(__file__).resolve().parent.parent
    page = help_text(folder/'README.md') if (folder/'SKILL.md').is_file() else ''
    guide = help_text(help_root()/'README.md') or help_text(Path(__file__).resolve().with_name('provider-help.md'))
    rules = page + '\n' + guide
    matches = [(prefix, note) for prefix,note in re.findall(r'^- \x60([^\x60]+)\x60 [-\u2014] (.+)$', rules, re.M)
               if label.casefold().startswith(prefix.casefold())]
    note = max(matches, key=lambda item:len(item[0]))[1] if matches else ''
    if label.startswith(('[job]', '[disabled]', '[folder]')):
        note = ('Enter this folder. Esc goes up one level.' if label.startswith('[folder]') else
                'Select this Jenkins item for review. Check buildability before confirming a run.')
    if title.startswith('REST results'):
        note = 'Select this endpoint to inspect its path and parameters. Check permissions before approving a write.'
    if not note:
        words = set(re.findall('[a-z0-9]{4,}', label.lower()))
        paragraphs = [s for s in page.split('\n\n') if s and not s.startswith(('#', '!', '|', '\x60\x60\x60'))]
        if words and paragraphs:
            best = max(paragraphs, key=lambda s:len(words.intersection(re.findall('[a-z0-9]{4,}',s.lower()))))
            if words.intersection(re.findall('[a-z0-9]{4,}',best.lower())):
                note = best
    details = f'[{shortcut}] {label}\n\n' + (note or 'Use the highlighted shortcut or Enter. Review the target and any confirmation before proceeding.')
    if page:
        details += '\n\nSkill guide\n\n' + page
    show_help('Help | '+title, details, read, inside)


def menu_key(title, rows, read, initial='', formatter=paint, *, folder=None):
    """Return the same shortcut for a key press or a highlighted selection."""
    selected = next((i for i, row in enumerate(rows) if row[0] == initial), 0)
    previous = 0
    while True:
        cols, lines = shutil.get_terminal_size()
        width = max(12, cols-2)
        height = min(len(rows), max(1, lines-5))
        start = max(0, min(selected-height//2, len(rows)-height))
        if previous:
            print(f'\033[{previous}A', end='')
        output = [formatter(title[:width], '1;36')]
        for i in range(start, start+height):
            shortcut, icon, label = rows[i]
            mark = '> ' if i == selected else '  '
            if VT and 'utf' in (sys.stdout.encoding or '').lower() and cols >= 40:
                mark += icon + '\033[7G'
            else:
                mark += '    '
            badge = formatter(f'[{shortcut}]'.ljust(9), '30;106')
            text = ' '.join(label.split())[:max(1, width-16)]
            output.append(mark + badge + ' ' + (formatter(text, '97;44') if i == selected else text))
        output.append(f'{selected+1}/{len(rows)}  ? Help  Up/Down  Enter select  |  Shortcut key'[:width])
        if VT:
            print(''.join('\r\033[2K' + line + '\n' for line in output), end='', flush=True)
            previous = len(output)
        else:
            print(*output, sep='\n', flush=True)
        pressed = read().upper()
        if pressed == '?':
            menu_help(title, rows[selected], folder, key)
            continue
        if pressed == 'ENTER':
            return rows[selected][0].upper()
        if pressed not in ('UP', 'DOWN', 'HOME', 'END', 'PGUP', 'PGDN'):
            return pressed
        selected = move(pressed, selected, height, len(rows))


_JOINERS = '\u200c\u200d'
_RTL = re.compile(r'[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]')


def printable(text):
    return text.isprintable() or all(c.isprintable() or c in _JOINERS for c in text)


@lru_cache(maxsize=1)
def _icu_layout():
    """Use the OS ICU runtime without adding Python dependencies to remote skills."""
    import ctypes as ct
    from ctypes.util import find_library
    try:
        if os.name == 'nt':
            lib = ct.CDLL('icu.dll', winmode=0x800)
        else:
            name = find_library('icucore' if sys.platform=='darwin' else 'icuuc')
            if not name:
                return None
            lib = ct.CDLL(name)
        suffix = ''
        if not hasattr(lib,'ubidi_open'):
            version = re.search(r'(?:so\.|icuuc\.)(\d+)',lib._name)
            if not version:
                return None
            suffix = '_'+version[1]
        ptr, num = ct.c_void_p, ct.c_int32
        def bind(name, result, *args):
            fn = getattr(lib,name+suffix)
            fn.argtypes, fn.restype = args, result
            return fn
        create = bind('ubidi_open',ptr)
        close = bind('ubidi_close',None,ptr)
        para = bind('ubidi_setPara',None,ptr,ptr,num,ct.c_uint8,ptr,ptr)
        mapping = bind('ubidi_getVisualMap',None,ptr,ptr,ptr)
        level = bind('ubidi_getLevelAt',ct.c_uint8,ptr,num)
        mirror = bind('u_charMirror',num,num)
        shape = bind('u_shapeArabic',num,ptr,num,ptr,num,ct.c_uint32,ptr)
    except (OSError,AttributeError):
        return None

    def layout(text, base=0):
        # ICU indexes UTF-16 units. Map surrogate pairs back to one Python index.
        raw = text.encode('utf-16-le' if sys.byteorder=='little' else 'utf-16-be','surrogatepass')
        n = len(raw)//2
        source = (ct.c_uint16*n).from_buffer_copy(raw)
        shaped, indices, error = (ct.c_uint16*n)(), (num*n)(), num()
        obj = create()
        if not obj:
            return text, range(len(text))
        try:
            para(obj,source,n,base,None,ct.byref(error))
            mapping(obj,indices,ct.byref(error))
            if error.value>0:
                return text, range(len(text))
            # LETTERS_SHAPE | LENGTH_FIXED_SPACES_NEAR keeps source offsets stable.
            count = shape(source,n,shaped,n,9,ct.byref(error))
            if count!=n or error.value>0:
                shaped = source
            starts = {}
            unit = 0
            for i,ch in enumerate(text):
                starts[unit] = i
                unit += 1+(ord(ch)>65535)
            glyphs, order = [], []
            for u in indices:
                if u not in starts:
                    continue
                i = starts[u]
                ch = text[i]
                if ord(ch)<=65535:
                    ch = chr(shaped[u])
                    if ch==' ' and text[i]!=' ':
                        ch = '\u200b'  # unused slot next to a lam-alef ligature
                    if unicodedata.mirrored(ch) and level(obj,u)%2:
                        ch = chr(mirror(ord(ch)))
                order.append(i)
                glyphs.append(ch)
            # Keep combining marks attached to their logical base.
            for j in range(len(order)-1):
                if unicodedata.combining(text[order[j]]) and order[j]==order[j+1]+1:
                    k = j+1
                    while k+1<len(order) and unicodedata.combining(text[order[k]]) and order[k]==order[k+1]+1:
                        k += 1
                    order[j:k+1] = reversed(order[j:k+1])
                    glyphs[j:k+1] = reversed(glyphs[j:k+1])
            return ''.join(glyphs), order
        finally:
            close(obj)
    return layout


# Keep JSON delimiters, grid columns and ANSI color sequences outside RTL runs.
_FIELDS = re.compile(r'("(?:[^"\\]|\\.)*"| \| )')


def visual_layout(text):
    """Return display glyphs and visual-to-source indices. Never mutate content."""
    if not text.isascii() and _RTL.search(text) and os.environ.get('SKILL_CLI_RTL','auto').lower()!='native':
        layout = _icu_layout()
        if layout:
            if '"' not in text and ' | ' not in text:
                return layout(text)
            parts, order = [], []
            offset = 0
            for part in _FIELDS.split(text):
                if part.startswith('"') and _RTL.search(part):
                    # First strong character determines direction inside a quoted value.
                    inner, positions = layout(part[1:-1],0xfe)
                    glyphs = '"'+inner+'"'
                    indices = [0,*(j+1 for j in positions),len(part)-1]
                elif _RTL.search(part):
                    glyphs, indices = layout(part)
                else:
                    glyphs, indices = part, range(len(part))
                parts.append(glyphs)
                order.extend(offset+i for i in indices)
                offset += len(part)
            return ''.join(parts), order
    return text, range(len(text))


def visual(text):
    if text.isascii() or not _RTL.search(text):
        return text
    def segment(part):
        if part.startswith('\x1b'):
            return part
        if '\u258f' in part:
            pos = part.index('\u258f')
            raw = part[:pos]+part[pos+1:]
            shown, order = visual_layout(raw)
            at = visual_caret(raw,order,pos)
            return shown[:at]+'|'+shown[at:]
        return visual_layout(part)[0]
    return ''.join(segment(part)
                   for part in re.split(r'(\x1b\[[0-9;]*m)',text))


def visual_caret(text, order, pos):
    if isinstance(order,range):
        return pos
    if pos and unicodedata.bidirectional(text[pos-1]) in ('R','AL','NSM'):
        return order.index(pos-1)
    if pos<len(text):
        return order.index(pos)+int(unicodedata.bidirectional(text[pos]) in ('R','AL'))
    return len(text)


class _DisplayRow(str):
    """Already mapped to visual order before applying highlight colors."""


def display_row(text):
    if isinstance(text,_DisplayRow) or text.isascii() or not _RTL.search(text):
        return text
    result = visual(text)
    return result + ' '*sum(c in '\u200b\u200c\u200d' or bool(unicodedata.combining(c)) for c in result)


def path_matches(prefix, folders=False):
    """Only enumerate an explicitly typed absolute local directory on Tab."""
    path = prefix.lstrip('"')
    if not os.path.isabs(path) or path.startswith(('\\\\','//')):
        return []
    parent, part = os.path.split(path)
    try:
        with os.scandir(parent) as entries:
            return sorted((prefix[:len(prefix)-len(part)] + entry.name
                           for entry in entries if entry.name.isprintable()
                           and entry.name.casefold().startswith(part.casefold())
                           and (not folders or entry.is_dir())), key=str.casefold)
    except (OSError,ValueError):
        return []


def prompt_options(label, suggest, old):
    options = [suggest] if isinstance(suggest,str) else list(suggest)
    options.append(old)
    if ' | ' in label:
        for item in label.split(' | '):
            hit = re.match(r'^\[?([A-Z0-9])\]?\s+(.+)',item)
            if hit:
                options.append(hit[1])
    if label.endswith(('[y/N]','[Y/n]')):
        options.extend(('y','n') if label.endswith('[Y/n]') else ('n','y'))
    return tuple(dict.fromkeys(v for v in options if v and printable(v)))


def input_line(prompt, read, completion='', value='', secret=False, interrupts=(), *, paths=None):
    """Edit a single line with a scrolling viewport. Never echo hidden input."""
    def width(text):
        return sum(0 if ch in "\u200b\u200c\u200d" or unicodedata.combining(ch) else
                   2 if unicodedata.east_asian_width(ch) in 'WF' else 1 for ch in text)

    cols = max(4, shutil.get_terminal_size().columns)
    room = cols - width(re.sub(r'\x1b\[[0-9;]*m', '', prompt)) % cols - 1
    if room < min(12, cols-1) and not secret:
        prompt += '\n'
        room = cols-1
    print(visual(prompt), end='', flush=True)
    matches = []
    options = (completion,) if isinstance(completion,str) else completion
    pos = len(value)
    start = previous = cursor = 0
    while True:
        if not secret:
            shown, order = visual_layout(value)
            caret = visual_caret(value,order,pos)
            start = min(start, caret)
            while caret-start > room or width(shown[start:caret]) > room:
                start += 1
            visible = shown[start:start+room]
            while width(visible) > room:
                visible = visible[:-1]
            size = width(visible)
            offset = width(shown[start:caret])
            print('\b'*cursor + visible + ' '*max(0,previous-size) +
                  '\b'*(max(previous,size)-offset), end='', flush=True)
            previous, cursor = size, offset
        k = read()
        if k == 'ENTER' or k in interrupts:
            print()
            return value, k
        if k != 'TAB':
            matches = []
        if k in ('LEFT','RIGHT'):
            pos = min(len(value), max(0, pos + (1 if k=='RIGHT' else -1)))
        elif k in ('HOME','UP'):
            pos = 0
        elif k in ('END','DOWN'):
            pos = len(value)
        elif k == 'TAB' and not secret:
            if not matches:
                prefix = value[:pos]
                matches = [v for v in options if v and v.casefold().startswith(prefix.casefold())]
                if paths and prefix:
                    matches = list(dict.fromkeys(matches + path_matches(prefix, paths=='folder')))
                suffix = value[pos:]
                if suffix:
                    # A completion may fill a gap, but must never discard the tail.
                    matches = [v[:-len(suffix)] + suffix for v in matches
                               if len(v)>=len(value) and v.casefold().endswith(suffix.casefold())]
                index = 0
            if matches:
                value = matches[index]
                pos = len(value)
                index = (index+1) % len(matches)
        elif k == 'BS' and pos:
            value = value[:pos-1] + value[pos:]
            pos -= 1
        elif k == 'DEL':
            value = value[:pos] + value[pos+1:]
        elif len(k)==1 and printable(k):
            value = value[:pos] + k + value[pos:]
            pos += 1


class Defaults:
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
        self.slug = slug

    def remember(self, field, value):
        self.data[field] = value
        with tempfile.NamedTemporaryFile('w', dir=self.home, delete=False, encoding='utf8') as f:
            json.dump(self.data, f)
        os.replace(f.name, self.state)


class UI(Defaults):
    def __init__(self, slug):
        super().__init__(slug)
        self.folder = log_folder(slug)
        self.folder.mkdir(mode=0o700, exist_ok=True)
        if not private(self.folder):
            raise OSError('Unsafe log directory')
        self.log = self.folder / (datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-') + secrets.token_hex(6) + '.log')
        self.log.touch(mode=0o600, exist_ok=False)
        self.run_log = None
        self.trace = False
        self.api = None
        self.event('start')

    def event(self, code):
        from datetime import datetime
        if not re.fullmatch('[a-z_-]{1,48}', code):
            raise ValueError('Use fixed event codes')
        line = datetime.now().isoformat(timespec='seconds') + ' ' + code
        with self.log.open('a', encoding='utf8') as f:
            print(line, file=f)
        if self.run_log:
            try:
                if self.run_log.is_symlink() or not private(self.run_log.parent):
                    raise OSError
                with self.run_log.open('a', encoding='ascii') as stream:
                    print(line, file=stream)
            except OSError:
                self.run_log = None
                print('Run history unavailable. Session events remain under Z.')
        if self.trace:
            print(line)

    def prerequisites(self, required, missing):
        """Report only declared executable identifiers, never PATH or process output."""
        self.event('missing_tools' if missing else 'prerequisites_checked')
        if not self.run_log:
            return
        try:
            if self.run_log.is_symlink() or not private(self.run_log.parent):
                raise OSError
            with self.run_log.open('a', encoding='ascii') as stream:
                for tool in required:
                    if re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.+-]{0,95}', tool):
                        print(tool, '|', 'missing' if tool in missing else 'found', file=stream)
                if 'Python 3.10+' in missing:
                    print('Python 3.10+ | missing', file=stream)
        except OSError:
            print('Could not append prerequisite details.')

    def begin_run(self, shortcut):
        """Only fixed menu identifiers and event codes may enter a receipt."""
        self.run_log = None
        if not isinstance(shortcut, str) or not re.fullmatch('[A-Za-z0-9]', shortcut):
            return
        try:
            folder = self.folder / 'runs'
            if not private(self.folder):
                raise OSError
            folder.mkdir(mode=0o700, exist_ok=True)
            if not private(folder):
                raise OSError
            stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-')
            path = folder / (stamp + secrets.token_hex(6) + '.log')
            with path.open('x', encoding='ascii') as stream:
                print('Action', shortcut.upper(), '| Selected only. Verify outcome separately.', file=stream)
            self.run_log = path
        except OSError:
            print('Could not create run history. Use Z for session events.')

    def history(self, latest=False):
        folder = self.folder / 'runs'

        def entries():
            if not private(self.folder) or not private(folder):
                return []
            return [(self.slug, p) for p in folder.iterdir()
                    if re.fullmatch(r'[0-9]{8}-[0-9]{6}-[0-9a-f]{12}\.log', p.name)
                    and not p.is_symlink() and p.is_file()]

        view_logs([self.slug], source=entries, choose=not latest, full=True)

    def guided(self, title, actions):
        """Return a reviewed choice to the original dispatcher, never replay it."""
        options = [row for row in actions if row[0] not in ('R', 'F', 'X', '@', 'Z', 'V')]
        if not options:
            return None
        try:
            choice = self.menu('1. Choose an action to review', options)
            row = next(item for item in options if item[0] == choice)
            while True:
                decision = self.menu('2. ' + row[2] + ' / verify target and scope', [
                    ('B', '<', 'Back without running'), ('H', '?', 'Read action help'),
                    ('8', '#', 'Run history'), ('9', '>', 'Latest run log'),
                    ('C', '>', 'Continue to action with normal checks and approvals')])
                if decision == 'C':
                    return choice
                if decision == 'B':
                    return None
                if decision == 'H':
                    menu_help(title, row, self.slug)
                else:
                    self.history(decision == '9')
        except Jump as exc:
            if exc.args and exc.args[0] == 'BACK':
                return None
            raise

    def nav(self, k):
        if k in ('LOG', '/logs'):
            self.viewer()
        elif k in ('API', '/api') and self.api:
            self.api()
        elif k in ('BACK', 'MAIN', 'SERVICE', '/back', '/home', '/service', '/BACK', '/HOME', '/SERVICE'):
            raise Jump(k)
        else:
            return False
        return True

    def edit(self, title, initial='', limit=24000):
        """Visible public text only. Hidden tokens and approval prompts use ask()."""
        from text_editor import edit
        value = edit(title, initial, limit)
        if value is None:
            raise Jump('BACK')
        return value

    def ask(self, label, field=None, default='', secret=False, *, suggest=''):
        if secret and (field or default or not TTY):
            raise ValueError('Hidden input requires a terminal and no defaults')
        old = str(self.data.get(field, default)) if field else default
        if not printable(old):
            old = ''
        completion = ()
        paths = None
        if not secret:
            if not suggest and not old and not field:
                match = re.fullmatch(
                    r'Type ((?:[ABCD]|PUSH|INIT|LINK|INSTALL) [A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?|SUDO|SMOKE|USE|REVIEWED|SAVE|RUN|TEST|FETCH|EXPORT|LOCAL|GRANT|BACKUP) .+', label)
                suggest = match[1] if match else ''
            completion = prompt_options(label, suggest, old)
            if re.search(r'\babsolute\b',label,re.I):
                paths = 'folder' if re.search(r'\b(folder|directory)\b',label,re.I) and not re.search(r'\b(file|pem)\b',label,re.I) else 'file'
            if suggest and completion and not label.startswith('Type '):
                label += ' ['+', '.join(completion)+']'
            if TTY and (completion or paths):
                label += ' [Tab cycles, Enter confirms]' if len(completion)>1 or paths else ' [Tab fills, Enter confirms]'
        prompt = paint(label + (f' [{old}]' if old else '') + ' > ', '1;36')
        buf = ''
        while True:
            if not TTY:
                buf = input(prompt)
                if self.nav(buf):
                    continue
                break
            buf, c = input_line(prompt, key, completion, buf, secret,
                                ('LOG','API','BACK','SERVICE','MAIN'), paths=paths)
            if c != 'ENTER':
                self.nav(c)
            elif not secret and buf == '/ai':
                from skill_ai import help_session
                help_session(self.slug)
                buf = ''
            else:
                break
        value = buf if secret else buf.strip() or old
        if field and value:
            self.remember(field, value)
        return value

    def workflow(self, title, actions, *, transient=()):
        """Checkpoint a menu choice before dispatch. Resume always re-enters its review."""
        labels = {key: label for key, _, label in actions if key not in ('R', 'F', *transient)}
        last = self.data.get('action')
        rows = [row for row in actions if row[0] not in ('R', 'F')]
        if isinstance(last, str) and last in labels:
            rows.append(('R', '>', 'Resume ' + last + ' / ' + labels[last]))
        rows.append(('F', '-', 'Forget action and saved inputs'))
        choice = self.menu(title, rows, root=True)
        if choice == 'F':
            if self.data.get('pending') or self.data.get('rest_pending'):
                print('Resolve the pending change before clearing defaults.')
                raise Jump('BACK')
            self.data.clear()
            self.state.unlink(missing_ok=True)
            if not any(key == 'F' for key, _, _ in actions):
                raise Jump('BACK')
            return choice
        if choice == 'R':
            choice = last
        if choice in labels:
            self.remember('action', choice)
        return choice

    def menu(self, title, actions, root=False, service=False):
        rows = list(actions)
        shortcuts = {row[0] for row in rows}
        # Generated starters already expose G/I/L through run_history.
        tools = root and not shortcuts.intersection('789') and not getattr(self, 'custom_history', False)
        if root:
            self.run_log = None
        if tools:
            rows.extend([('7', '>', 'Guided action review'), ('8', '#', 'Run history'),
                         ('9', '>', 'Latest run log')])
        rows += [('V','🔎','Toggle concise trace')]
        if self.api:
            rows.append(('Ctrl+R','🧭','API explorer'))
        rows.append(('@','?','AI help / customize (LangChain)'))
        rows.append(('Z','📜','Logs (Ctrl+G)'))
        if not root:
            rows.append(('Esc','↩','Back (Ctrl+K)'))
            if service:
                rows.append(('Ctrl+O','🖥','Connected service'))
            rows.append(('Ctrl+U','🏠','Main menu'))
        caller = os.environ.get('SKILL_RETURN_TO', '')
        caption = 'Back to ' + caller if re.fullmatch('[a-z0-9-]+', caller) else 'Exit'
        rows.append(('X','🚪',caption))
        while True:
            if TTY:
                k = menu_key(title, rows, key, folder=getattr(self, 'slug', None))
                k = {'ESC':'BACK', 'CTRL+R':'API', 'CTRL+O':'SERVICE', 'CTRL+U':'MAIN'}.get(k, k)
            else:
                print(paint('\n' + title, '1;36'))
                for shortcut, icon, label in rows:
                    prefix = '  ' + icon + '\033[7G' if VT and 'utf' in sys.stdout.encoding.lower() else '  *   '
                    print(prefix + paint(('[' + shortcut + ']').ljust(11), '30;106') + ' ' + label)
                print('? + shortcut for help, e.g. ?Z')
                k = key().upper()
                if k.startswith('?'):
                    selected = next((r for r in rows if r[0].upper()==k[1:]), None)
                    if selected:
                        menu_help(title, selected, getattr(self, 'slug', None))
                    else:
                        show_help(title, '\n'.join(f'[{r[0]}] {r[2]}' for r in rows))
                    continue
            if tools and k in ('8', '9'):
                self.history(k == '9')
                continue
            if tools and k == '7':
                k = self.guided(title, actions)
                if not k:
                    continue
            if k == 'X':
                raise SystemExit
            if k == '@':
                from skill_ai import help_session
                help_session(self.slug)
                continue
            if k == 'V':
                self.trace = not self.trace
                print('Trace', self.trace)
            elif k in ('Z','LOG','/LOGS'):
                self.viewer()
            elif not self.nav(k) and k in {r[0] for r in actions}:
                if tools and k != 'F':
                    self.begin_run(self.data.get('action', k) if k == 'R' else k)
                return k

    def viewer(self):
        view_logs([self.slug], key if VT else None)


def open_setup(root, caller, name, host=None):
    import subprocess

    paths = {'docker-setup': 'containers', 'java': 'frameworks', 'python': 'frameworks'}
    if root is None or name not in paths:
        print("Open the setup skill from the skills checkout.")
        return
    script = root / paths[name] / name / "scripts/cli.py"
    if not script.exists():
        script = root / name / "scripts/cli.py"
    if script.parent == caller or not script.is_file() or script.resolve() != script:
        print(name + " sibling unavailable. Check the skills checkout.")
        return
    if caller.parent.name == "jenkins":
        print("Set up", name, "on the Jenkins host or actual build agent. Choose S for SSH.", flush=True)
    env = dict(os.environ, SKILL_RETURN_TO=caller.parent.name)
    if host:
        env["SKILL_JENKINS_HOST"] = host
    try:
        result = subprocess.run([sys.executable, "-B", str(script)], cwd=script.parents[1], env=env)
        if result.returncode:
            print("Setup exited with status", result.returncode)
    except OSError:
        print("Could not launch setup. Check Python and local permissions.")


def log_folder(slug):
    if not re.fullmatch('[a-z0-9-]+', slug):
        raise ValueError('Invalid skill name')
    suffix = '' if os.name == 'nt' else '-' + str(os.getuid())
    return Path(tempfile.gettempdir()).resolve() / (slug + '-cli-logs' + suffix)


def private(folder):
    return (folder.is_dir() and not folder.is_symlink() and folder.resolve() == folder.parent.resolve() / folder.name
            and (os.name == 'nt' or (folder.stat().st_uid == os.getuid()
                                     and not folder.stat().st_mode & 0o077)))


def logs(slugs):
    result = []
    for slug in slugs:
        folder = log_folder(slug)
        if private(folder):
            result.extend((slug, p) for p in folder.iterdir() if
                          re.fullmatch(r'[0-9]{8}-[0-9]{6}-(?:build-[0-9]{1,20}-)?[0-9a-f]{12}\.log', p.name)
                          and not p.is_symlink() and p.is_file())
    return result


def created(path):
    # Linux ctime is metadata change time. The filename records creation in UTC.
    stat = path.stat()
    return getattr(stat, 'st_birthtime', None) or datetime.strptime(
        path.name[:15], '%Y%m%d-%H%M%S').replace(tzinfo=timezone.utc).timestamp()


def ordered(entries, field='M', descending=True):
    def value(entry):
        slug, path = entry
        if field == 'N':
            return slug.casefold(), path.name.casefold()
        return (created(path) if field == 'C' else path.stat().st_mtime_ns, slug, path.name)
    return sorted(entries, key=value, reverse=descending)


def read_log(path):
    if path.is_symlink() or not path.is_file() or not private(path.parent):
        raise OSError
    with path.open('rb') as stream:
        data = stream.read(524289)
    lines = data[:524288].decode('ascii', 'replace').splitlines()
    if len(data) > 524288:
        lines.append('[Preview limited to 512 KiB]')
    return [re.sub('[^ -~]', '?', line) for line in lines] or ['(empty)']


_screen_depth = 0


@contextmanager
def screen():
    global _screen_depth
    _screen_depth += 1
    if VT and _screen_depth == 1:
        print('\033[?1049h\033[?25l', end='', flush=True)
    try:
        yield
    finally:
        _screen_depth -= 1
        if VT and _screen_depth == 0:
            print('\033[0m\033[?25h\033[?1049l', end='', flush=True)


def buttons(labels, width):
    parts = []
    used = 0
    for i, label in enumerate(labels):
        reserve = len(labels[-1]) + 2 if i < len(labels)-1 else 0
        if used + len(label) + 2 + reserve > width:
            continue
        shortcut, _, caption = label.partition(' ')
        parts.append(paint(' ' + shortcut + ' ', '97;44') + paint(caption + ' ', '30;106'))
        used += len(label) + 2
    return ''.join(parts)


def size():
    cols, rows = shutil.get_terminal_size()
    return max(12, cols-4), max(1, rows-6)


# Commands are internal events. Only named shortcut overrides are persisted.
NAV = [('First','HOME'),('Last','END'),('Page up','PGUP'),('Page down','PGDN'),
       ('Up','UP'),('Down','DOWN'),('Left','LEFT'),('Right','RIGHT')]
BARS = {
    'editor': {
        'File':[('Accept','\x0f'),('Cancel','\x18')],
        'Edit':[('Undo','\x1a'),('Redo','\x12'),('Mark','\x14'),('Select all','\x01'),
                ('Cut','\x0b'),('Copy','\x19'),('Paste','\x15')],
        'Search':[('Find','\x17'),('Next','\x0e'),('Replace','\x1c'),('Go to line','\x0c')],
        'Navigate':NAV, 'AI':[('Generate or refine','\x05')]},
    'viewer': {'File':[('Back','Q')], 'Search':[('Find','/'),('Next','TAB'),('Previous','P'),
              ('Case sensitive','C'),('Regular expression','R')], 'Navigate':NAV},
    'picker': {'File':[('Open','ENTER'),('Back','Q')],
               'Sort':[('Name','N'),('Created','C'),('Modified','M'),('Ascending','A'),('Descending','D')],
               'Navigate':NAV}
}
BARS['logs'] = dict(BARS['viewer'],File=[('Files','F'),('Reload','U'),('Back','Q')])
for _groups in BARS.values():
    _groups['Help']=[('Keyboard guide','GUIDE'),('Change shortcuts','CONFIG'),('Reset this view','RESET')]


def shortcut_file():
    return Path.home()/'.config'/'skill-cli'/'shortcuts.json'


def allowed_shortcuts(scope):
    reserved={name[0] for name in BARS[scope]}
    return ['ALT+'+c for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' if c not in reserved]+[
        'F'+str(i) for i in range(1,13) if i!=10]


def bindings(scope):
    return {name:code for rows in BARS[scope].values() for name,code in rows
            if code not in ('CONFIG','RESET','GUIDE')}


def valid_ai(ai):
    return (isinstance(ai,dict) and set(ai)=={'provider','model','resource','login'}
            and all(isinstance(v,str) for v in ai.values())
            and ai['provider'] in tuple('ZFVLTMOCGQHA')
            and ai['login'] in ('token','cli','anonymous')
            and (ai['login']=='token' or (ai['provider'],ai['login']) in [('H','cli'),('L','anonymous')])
            and bool(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,120}',ai['model']))
            and bool(re.fullmatch(r'[a-z0-9-]{0,64}',ai['resource']))
            and not re.search(r'(?i)(sk-|gh[pousr]_|github_pat_|gsk_|AIza|AKIA)[\w-]{8,}',ai['model']+ai['resource']))


def save_ai(ai):
    if not valid_ai(ai):
        raise ValueError('Invalid provider preferences')
    _save_preferences('ai', ai)


def preferences():
    path=shortcut_file()
    try:
        if path.is_symlink() or path.stat().st_size>32768:
            return {}
        raw=json.loads(path.read_text(encoding='utf8'))
        result={}
        ai = raw.get('ai')
        if valid_ai(ai):
            result['ai'] = ai
        for section in BARS:
            valid={}
            for name,value in raw.get(section,{}).items():
                if name in bindings(section) and value in allowed_shortcuts(section) and value not in valid.values():
                    valid[name]=value
            result[section]=valid
        return result
    except (OSError,ValueError,AttributeError,RecursionError):
        return {}


def save_shortcuts(scope, changes):
    if scope not in BARS or any(name not in bindings(scope) or v not in allowed_shortcuts(scope)
                               for name,v in changes.items()) or len(set(changes.values()))!=len(changes):
        raise ValueError('Reserved or duplicate key')
    _save_preferences(scope, changes)


def _save_preferences(scope, changes):
    path=shortcut_file()
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if path.is_symlink() or path.parent.is_symlink():
        raise OSError('Unsafe preference location')
    obj=preferences()
    obj[scope]=changes
    with tempfile.NamedTemporaryFile('w',dir=path.parent,encoding='utf8',delete=False) as out:
        json.dump(obj,out,indent=2)
    os.replace(out.name,path)


def win_key(c):
    # Extended scan codes from the Windows console.
    n=ord(c)
    for start,group in [(16,'QWERTYUIOP'),(30,'ASDFGHJKL'),(44,'ZXCVBNM')]:
        if start<=n<start+len(group):
            return 'ALT+'+group[n-start]
    if 59<=n<=68:
        return 'F'+str(n-58)
    return {133:'F11',134:'F12'}.get(n,'')


_tracking = False


@contextmanager
def mouse_tracking(enabled=True):
    """Request SGR button/drag events only while a text surface owns input."""
    global _tracking
    # Leave Quick Edit and terminal-native mouse selection alone by default.
    if enabled and os.getenv('SKILL_MOUSE_CAPTURE')!='1':
        yield
        return
    if not VT or not TTY or enabled==_tracking:
        yield
        return
    previous = _tracking
    mode = None
    if os.name=='nt':
        import ctypes,msvcrt
        kernel = ctypes.windll.kernel32
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno()))
        old = ctypes.c_ulong()
        if kernel.GetConsoleMode(handle,ctypes.byref(old)):
            mode = old.value
            if enabled:
                kernel.SetConsoleMode(handle,(mode|0x280) & ~0x40)
            else:
                kernel.SetConsoleMode(handle,mode & ~0x200)
    def set_mode(on):
        global _tracking
        _tracking = on
        print('\033[?1002h\033[?1006h' if on else '\033[?1002l\033[?1006l',end='',flush=True)
    try:
        set_mode(enabled)
        yield
    finally:
        if mode is not None:
            kernel.SetConsoleMode(handle,mode)
        set_mode(previous)


def pointer(event):
    if isinstance(event,str) and event.startswith('MOUSE:'):
        _,kind,x,y = event.split(':')
        return kind,int(x),int(y)
    return None


def selection_text(lines,start,end,source=None):
    (a,x),(b,y) = sorted((start,end))
    if a==b:
        return lines[a][x:y]
    # Preserve real line endings when a command wraps across display rows.
    if source is not None:
        original = source.expandtabs(4)
        offset = 0
        for i,row in enumerate(lines[:b+1]):
            pos = original.find(row,offset)
            if pos<0 or original[offset:pos].strip():
                break
            if i==a:
                begin = pos+x
            if i==b:
                return original[begin:pos+y]
            offset = pos+len(row)
    return '\n'.join([lines[a][x:],*lines[a+1:b],lines[b][:y]])


def escape_key(seq):
    mouse = re.fullmatch(r'\[<(\d+);(\d+);(\d+)([Mm])',seq)
    if mouse:
        button = int(mouse[1])
        if button in (64,65):
            return 'UP' if button==64 else 'DOWN'
        if button not in (0,32):
            return ''
        kind = 'UP' if mouse[4]=='m' else 'DRAG' if button else 'DOWN'
        return f'MOUSE:{kind}:{mouse[2]}:{mouse[3]}'
    shifted = re.fullmatch(r'\[1;2([ABCDHF])',seq)
    if shifted:
        return 'SHIFT+'+escape_key('['+shifted[1])
    if len(seq)==1 and seq.isascii() and seq.isalpha():
        return 'ALT+'+seq.upper()
    seq = seq.rstrip('~')
    arrows = {'A':'UP','B':'DOWN','C':'RIGHT','D':'LEFT','H':'HOME','F':'END'}
    if len(seq)==2 and seq[0] in '[O' and seq[1] in arrows:
        return arrows[seq[1]]
    special = {'[1':'HOME','[4':'END','[3':'DEL','[5':'PGUP','[6':'PGDN','[21;1':'F10'}
    return special.get(seq) or dict(zip(('OP','OQ','OR','OS','[15','[17','[18','[19','[20','[21','[23','[24'),
                    ('F'+str(i) for i in range(1,13)))).get(seq,'')


def windows_escape(console, fallback):
    """Read a complete VT key, including fragmented CSI sequences."""
    import time
    seq = ''
    until = time.monotonic()+0.06
    while len(seq)<32 and time.monotonic()<until:
        if not console.kbhit():
            time.sleep(0.002)
            continue
        seq += console.getwch()
        if seq not in ('[','O') and (seq[-1].isalpha() or seq.endswith('~')):
            break
    return escape_key(seq) or fallback


def menu_event(k):
    if isinstance(k,tuple):
        return ''
    return {'\r':'ENTER','\n':'ENTER','\x1b':'BACK','\x18':'BACK'}.get(k,k.upper())


def key_label(code):
    return 'Ctrl+'+chr(ord(code)+64) if len(code)==1 and ord(code)<32 else code


class MenuBar:
    def __init__(self,scope):
        self.scope=scope
        self.background = ''
        self.opened = False
        self.groups=BARS[scope]
        self.custom=preferences().get(scope,{})

    def shortcut(self,name,code):
        if name in self.custom:
            return self.custom[name]
        if name=='Generate or refine' and 'F4' not in self.custom.values():
            return 'F4'
        return key_label(code)

    def hints(self,labels):
        codes={key_label(code):self.shortcut(name,code) for name,code in bindings(self.scope).items()}
        return [codes.get(label.split()[0].upper(),label.split()[0])+' '+label.partition(' ')[2] for label in labels]

    def caption(self,width):
        names='  '.join('['+name[0]+']'+name[1:] for name in self.groups)
        return ('F10  '+names+'  Ctrl+]  Esc closes')[:width]

    def overlay(self,heading,lines,index=0,column=1):
        cols,rows=shutil.get_terminal_size()
        # Compose from the last clean frame, never from the previous dropdown.
        self.opened = True
        count = max(1, rows-5)
        start = max(0,index-count+1)
        width = min(max(1,cols-4), max(map(len,[heading]+lines))+2)
        col = max(1,min(column,cols-width-2))
        active_name = '['+heading[0]+']'+heading[1:]
        caption = self.caption(cols-1).ljust(cols-1)
        if heading in self.groups:
            caption = caption.replace(active_name,paint(active_name,'97;44')+('\033[30;106m' if COLOR else ''))
        out = [self.background, '\033[?25l\033[H'+paint(caption,'30;106')]
        utf = 'utf' in (sys.stdout.encoding or '').lower()
        tl,tr,bl,br,h,v = '╔╗╚╝═║' if utf else '++++-|'
        edge = tl+h*width+tr
        out.append(f'\033[2;{col}H'+paint(edge if heading in self.groups else
                   tl+heading[:width].center(width,h)+tr,'30;106'))
        visible = lines[start:start+count]
        for j,label in enumerate(visible):
            active = j+start==index
            row = ('>' if active else ' ')+label
            out.append(f'\033[{j+3};{col}H'+paint(v+row[:width].ljust(width)+v,'97;44' if active else '30;106'))
        out.append(f'\033[{len(visible)+3};{col}H'+paint(bl+h*width+br,'30;106'))
        print(''.join(out),end='',flush=True)

    def pick(self,heading,items,read):
        i=0
        while True:
            self.overlay(heading,items,i)
            k=menu_event(read())
            if k in ('BACK','ESC','Q'):
                return None
            if k=='ENTER':
                return items[i]
            i=(i+{'UP':-1,'DOWN':1,'PGUP':-5,'PGDN':5}.get(k,0))%len(items)

    def configure(self,read):
        actions=bindings(self.scope)
        labels=[name+'  '+self.shortcut(name,code) for name,code in actions.items()]
        choice=self.pick('Choose action | Esc cancels',labels,read)
        if not choice:
            return
        name=list(actions)[labels.index(choice)]
        options=['Restore default']+[k for k in allowed_shortcuts(self.scope)
                                     if k not in self.custom.values() and (k!='F4' or self.scope!='editor' or name=='Generate or refine')]
        k=self.pick(name+' | Save with Enter',options,read)
        if k:
            update=self.custom.copy()
            update.pop(name,None)
            if k!='Restore default':
                update[name]=k
            self.save(update,read)

    def save(self,update,read):
        try:
            save_shortcuts(self.scope,update)
            self.custom=update
            msg='Saved for this user'
        except (OSError,ValueError):
            msg='Could not save shortcuts. Check permissions.'
        self.overlay(msg,['Press any key to return'])
        read()

    def dispatch(self,k,read):
        try:
            return self._dispatch(k,read)
        finally:
            if self.opened:
                self.opened = False
                print(self.background + ('\033[?25h' if self.scope=='editor' else ''),end='',flush=True)

    def _dispatch(self,k,read):
        if isinstance(k,tuple):
            return k
        event=menu_event(k)
        if k=='\x1d' or event=='F10' or event.startswith('ALT+'):
            names=list(self.groups)
            idx=0
            if event.startswith('ALT+'):
                for name,code in bindings(self.scope).items():
                    if self.custom.get(name)==event:
                        return code
                idx=next((i for i,n in enumerate(names) if n[0]==event[-1]),-1)
                if idx<0:
                    return ''
            cursor=0
            while True:
                group=names[idx]
                rows=self.groups[group]
                labels=[name+('  '+self.shortcut(name,code) if code not in ('GUIDE','CONFIG','RESET') and not code.startswith('MODE_') else '') for name,code in rows]
                self.overlay(group,labels,cursor,6+sum(len(n)+4 for n in names[:idx]))
                hit=menu_event(read())
                if hit in ('ESC','BACK','F10','Q','\x1d'):
                    return ''
                if hit in ('HOME','END'):
                    cursor=0 if hit=='HOME' else len(rows)-1
                elif hit in ('LEFT','RIGHT'):
                    idx=(idx+(-1 if hit=='LEFT' else 1))%len(names)
                    cursor=0
                elif hit in ('UP','DOWN'):
                    cursor=(cursor+(-1 if hit=='UP' else 1))%len(rows)
                elif hit=='ENTER':
                    code=rows[cursor][1]
                    if code=='CONFIG':
                        self.configure(read)
                    elif code=='RESET':
                        if self.pick('Restore default keys?', ['Cancel','Reset'],read)=='Reset':
                            self.save({},read)
                    elif code=='GUIDE':
                        self.overlay('Keyboard guide',['F10 or Ctrl+] opens menus','Then type the bracketed letter without Alt',
                            'Arrows move, Enter runs, Esc returns','Help > Change shortcuts','Press any key to return'])
                        read()
                    else:
                        return code
                    return ''
                else:
                    for i,n in enumerate(names):
                        if hit in (n[0].upper(),'ALT+'+n[0].upper()):
                            idx,cursor=i,0
                            break
        for name,code in bindings(self.scope).items():
            if event==self.shortcut(name,code) and event.startswith('F') and len(event)>1:
                return code
            if name in self.custom and (k if self.scope=='editor' else event)==code:
                return ''
        return k


def text_key(read):
    # Ctrl+C may arrive as SIGINT or as a literal character.
    try:
        return read()
    except KeyboardInterrupt:
        return '\x03'


def paste_system():
    """Read Unicode text only after an explicit Windows paste shortcut."""
    import ctypes as ct
    user,kernel = ct.windll.user32,ct.windll.kernel32
    user.GetClipboardData.restype = kernel.GlobalLock.restype = ct.c_void_p
    kernel.GlobalLock.argtypes = kernel.GlobalUnlock.argtypes = [ct.c_void_p]
    if not user.OpenClipboard(None):
        return None
    try:
        handle = user.GetClipboardData(13)
        ptr = kernel.GlobalLock(handle) if handle else None
        if not ptr:
            return None
        try:
            return ct.wstring_at(ptr)
        finally:
            kernel.GlobalUnlock(handle)
    finally:
        user.CloseClipboard()


def copy_system(value):
    """Copy only after an explicit shortcut. Never interpolate content into a command."""
    import subprocess
    try:
        if os.name == "nt":
            from ctypes import wintypes as wt
            import ctypes as ct
            user, kernel = ct.windll.user32, ct.windll.kernel32
            kernel.GlobalAlloc.argtypes = [wt.UINT,ct.c_size_t]
            kernel.GlobalAlloc.restype = kernel.GlobalLock.restype = ct.c_void_p
            kernel.GlobalLock.argtypes = kernel.GlobalUnlock.argtypes = kernel.GlobalFree.argtypes = [ct.c_void_p]
            user.SetClipboardData.argtypes = [wt.UINT,ct.c_void_p]
            user.SetClipboardData.restype = ct.c_void_p
            user.OpenClipboard.argtypes = [wt.HWND]
            kernel.GetConsoleWindow.restype = wt.HWND
            data = value.replace("\r\n","\n").replace("\n","\r\n").encode("utf-16-le")+b"\0\0"
            handle = kernel.GlobalAlloc(2,len(data))
            if not handle:
                raise OSError
            try:
                dest = kernel.GlobalLock(handle)
                if not dest:
                    raise OSError
                ct.memmove(dest,data,len(data))
                kernel.GlobalUnlock(handle)
                if not user.OpenClipboard(kernel.GetConsoleWindow()):
                    raise OSError
                try:
                    if not user.EmptyClipboard() or not user.SetClipboardData(13,handle):
                        raise OSError
                    handle = None
                finally:
                    user.CloseClipboard()
            finally:
                if handle:
                    kernel.GlobalFree(handle)
        else:
            choices = [["pbcopy"]] if sys.platform=="darwin" else [
                ["wl-copy"],["xclip","-selection","clipboard"],["xsel","--clipboard","--input"]]
            args = next((args for args in choices if shutil.which(args[0])),None)
            if not args:
                raise OSError
            subprocess.run(args,input=value.encode("utf8"),stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,check=True,timeout=5)
        return "Copied to system clipboard"
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return "Clipboard unavailable on this terminal host"


def path_header(bar, path, width, offset):
    text = ''.join(c if printable(c) else '?' for c in str(path))
    available = max(1,width-5)
    offset = max(0,min(offset,len(text)-available))
    bar.path_header = "Path " + ("<" if offset else " ") + text[offset:offset+available] + (">" if offset+available<len(text) else "")
    return offset


def frame_rows(title, body, status, labels, position, count, bar=None, *, reserve=0):
    width, height = size()
    height = max(1,height-reserve)
    if getattr(bar,"path_header",None):
        height = max(1,height-1)
    thumb = round((height-1)*position/max(1, count-1))
    rows = ['+' + (' ' + visual(title) + ' ')[:width+1].ljust(width+1, '-') + '+']
    if bar:
        if getattr(bar,"path_header",None):
            rows.insert(0,paint(bar.path_header[:width+3],'1;36'))
        rows.insert(0,paint(bar.caption(width+3),'30;106'))
    for i in range(height):
        rows.append('|' + (display_row(body[i]) if i < len(body) else ' '*width)
                    + ('#' if i == thumb else ':') + '|')
    rows += ['+' + '-'*(width+1) + '+', visual(status[:width+3]), buttons(bar.hints(labels) if bar else labels, width+3)]
    return rows


def frame(title, body, status, labels, position, count, bar=None):
    rows = frame_rows(title, body, status, labels, position, count, bar)
    rendered = ('\033[H\033[2J' if VT else '') + '\n'.join(rows)
    if bar:
        bar.background = rendered
    print(rendered, end='', flush=True)


def move(k, cursor, height, count):
    return max(0, min(count-1, cursor + {'UP':-1, 'DOWN':1, 'PGUP':-height,
                     'PGDN':height, 'HOME':-count, 'END':count}.get(k, 0)))


def picker(entries, selected, getkey, title='Logs'):
    bar=MenuBar('picker')
    field, desc, left = 'M', True, 0
    while entries:
        items = ordered(entries, field, desc)
        index = items.index(selected)
        w, h = size()
        start = index//h*h
        body = []
        for slug, path in items[start:start+h]:
            stamp = lambda t: datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M:%S')
            label = slug
            if title == 'Run history' and path.parent.name == 'runs':
                with path.open('rb') as stream:
                    match = re.match(rb'Action ([A-Z0-9]) ', stream.read(16))
                if match:
                    label += ' [' + match[1].decode('ascii') + ']'
            line = f'{stamp(created(path))}  {stamp(path.stat().st_mtime)}  {label}/{path.name}'
            active = (slug, path) == selected
            line = ('>' if active else ' ') + line[left:left+w-1].ljust(w-1)
            body.append(paint(line, '30;106') if active else line)
        sort = {'N':'Name', 'C':'Created', 'M':'Modified'}[field]
        frame(f'{title} / {sort} ' + ('DESC' if desc else 'ASC') + f'  {index+1}/{len(items)}', body,
              'Created              Modified             Skill / File   | Left/Right scroll',
              ['N Name','C Created','M Modified','A Asc','D Desc','Enter Open','Esc Back'], index, len(items),bar)
        k = bar.dispatch(getkey(),getkey).upper()
        if k in ('BACK','ESC','Q','/BACK','LOG','\x07'):
            return None
        if k == 'ENTER':
            return selected
        if k in ('N','C','M'):
            desc = not desc if field == k else k != 'N'
            field = k
        if k in ('A','D'):
            desc = k == 'D'
        left = max(0, min(max(0, 45+max(len(s)+len(p.name) for s,p in items)-w),
                          left + {'RIGHT':4,'LEFT':-4}.get(k,0)))
        selected = items[move(k, index, h, len(items))]


def matches(lines, term, case, regex):
    if not term:
        return {}
    pattern = re.compile(term if regex else re.escape(term), 0 if case else re.I)
    hits = {}
    for idx, line in enumerate(lines):
        spans = [m.span() for m in pattern.finditer(line) if m.end() > m.start()]
        if spans:
            hits[idx] = spans
    return hits


def search(lines, term, case, regex):
    if not regex or not term:
        return matches(lines, term, case, regex)
    # Bound regex evaluation time even for patterns with catastrophic backtracking.
    import subprocess
    import json
    try:
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve())],
                                input=json.dumps([lines, term, case]), text=True,
                                capture_output=True, timeout=2)
        if result.returncode:
            raise ValueError
        return {int(k): v for k, v in json.loads(result.stdout).items()}
    except (subprocess.TimeoutExpired, ValueError, RecursionError):
        raise ValueError("Invalid or slow regex") from None


def highlight(line, spans, left, width, selected):
    if _RTL.search(line):
        shown, order = visual_layout(line)
        visible = shown[left:left+width].ljust(width)
        bg = '30;46' if spans else '30;47' if selected else '0'
        marked = bytearray(len(line))
        for a,b in spans:
            a,b = max(0,a),min(len(line),b)
            if b>a:
                marked[a:b] = b'1'*(b-a)
        cells = [bool(marked[j]) for j in order[left:left+width]]
        cells.extend([False]*(width-len(cells)))
        chunks = []
        start = 0
        for end in range(1,width+1):
            if end==width or cells[start]!=cells[end]:
                chunks.append(paint(visible[start:end],'1;30;43' if cells[start] else bg))
                start = end
        padding = sum(ch in '\u200b\u200c\u200d' or bool(unicodedata.combining(ch)) for ch in visible)
        return _DisplayRow(''.join(chunks)+' '*padding)
    visible = line[left:left+width].ljust(width)
    bg = "30;46" if spans else "30;47" if selected else "0"
    pos = 0
    result = ""
    for a, b in spans:
        start, end = max(0, a-left), min(width, b-left)
        if end <= start:
            continue
        result += paint(visible[pos:start], bg) + paint(visible[start:end], "1;30;43")
        pos = end
    return result + paint(visible[pos:], bg)


@mouse_tracking()
def reader(title, lines, getkey, files=False, *, assistant=None, review=False,
           document=None, path=None, initial=0, copy_text=None):
    bar=MenuBar('logs' if files else 'viewer')
    if review:
        bar.groups = dict(bar.groups, Decision=[('Send reviewed request','S'),('Edit draft','E')])
    if assistant:
        bar.groups = dict(bar.groups, AI=[('Explain or troubleshoot','A')])
    file_items = [("Mark selection","F6"),("Copy selection","F7"),("Copy all","F8")]
    if path or document:
        file_items.append(("Copy path","F9"))
    if document:
        file_items.append(("Save As...","S"))
    bar.groups = dict(bar.groups, File=bar.groups['File']+file_items)
    cursor = top = initial
    col = 0
    anchor = None
    marking = dragging = False
    left = path_offset = 0
    query = message = ''
    case = regex = False
    hits = {}
    longest = max(map(len, lines), default=0)
    while True:
        w, h = size()
        if document:
            path = document.path
        if path or document:
            h = max(1,h-1)
            path_offset = path_header(bar,path or "Autosave unavailable",w,path_offset)
        top = min(max(top, cursor-h+1), cursor, max(0, len(lines)-h))
        left = min(max(0, left), max(0, longest-w))
        first,last = sorted((anchor or (cursor,col),(cursor,col)))
        def spans(i):
            if first!=last and first[0]<=i<=last[0]:
                return [(first[1] if i==first[0] else 0,last[1] if i==last[0] else len(lines[i]))]
            if cursor==i and not hits.get(i) and first==last:
                return [(col,col+1)]
            return hits.get(i,[])
        body = [highlight(lines[i], spans(i), left, w, cursor == i)
                for i in range(top, min(top+h, len(lines)))]
        status = message or (f'{cursor+1}/{len(lines)}  Col {col+1}  Drag or Shift+arrows  '
                             f'{len(hits)} hits  Case {case} Regex {regex}')
        labels = (['F Files','U Reload'] if files else []) + ['/ Find','Tab Next','P Prev','C Case','R Regex','Q Back']
        if review:
            labels = ['S Send','E Edit draft','Esc Back','/ Find','PgUp/PgDn Scroll']
        labels[0:0] = (['S Save As'] if document else []) +['F6 Mark','Ctrl+C/F7 Copy','F8 Copy all']+(['F9 Copy path'] if path else [])
        if assistant:
            labels.insert(0,'A Ask AI')
        if document and top+h<len(lines):
            labels.insert(0,'Down Back to bottom')
        frame(title + ' | READ ONLY', body, status, labels, cursor, len(lines),bar)
        k = bar.dispatch(text_key(getkey),getkey).upper()
        mouse = pointer(k)
        if mouse:
            kind,x,y = mouse
            row = y-3-int(bool(path or document))
            if kind=='DOWN':
                dragging = 0<=row<h and top+row<len(lines) and 2<=x<w+2
            if dragging:
                cursor = min(len(lines)-1,top+max(0,min(h-1,row)))
                col = min(len(lines[cursor]),left+max(0,x-2))
                _, order = visual_layout(lines[cursor])
                if col<len(order):
                    col = order[col]
                if kind=='DOWN':
                    anchor = cursor,col
                    marking = False
                if kind=='UP':
                    dragging = False
            message = ''
            continue
        if k=='F6':
            marking = not marking
            anchor = (cursor,col) if marking else None
            message = 'Marking | move with arrows, F7 copies' if marking else ''
            continue
        if k in ('F7','\x03'):
            message = copy_system(selection_text(lines,first,last,copy_text)) if first!=last else 'Use terminal copy for a mouse selection or F6 then arrows'
            continue
        shifted = k.startswith('SHIFT+')
        k = k.removeprefix('SHIFT+')
        if k in ('LEFT','RIGHT','UP','DOWN','PGUP','PGDN','HOME','END'):
            message = ''
            if shifted and anchor is None:
                anchor = cursor,col
            elif not shifted and not marking:
                anchor = None
            if k in ('LEFT','RIGHT'):
                col = max(0,min(len(lines[cursor]),col+(1 if k=='RIGHT' else -1)))
            elif (shifted or marking) and k in ('HOME','END'):
                col = 0 if k=='HOME' else len(lines[cursor])
                k = ''
            _, order = visual_layout(lines[cursor])
            screen_col = order.index(col) if col<len(order) else col
            left = max(0,min(screen_col,max(left,screen_col-w+1)))
        if k in ('BACK','ESC','Q','LOG','/BACK','\x07'):
            return
        if k in ('MAIN','SERVICE'):
            raise Jump(k)
        if k=='F8':
            message = copy_system(copy_text if copy_text is not None else '\n'.join(lines))
            continue
        if k=='F9' and (path or document):
            message = copy_system(str(path)) if path else "No saved path"
            continue
        if k=='S' and document:
            message = document.save_as()
            path_offset = 0
            continue
        if k in ('LEFT','RIGHT') and not (marking or shifted) and (path or document):
            path_offset += -4 if k=='LEFT' else 4
        if document and not (shifted or marking) and k=='DOWN' and top+h<len(lines):
            k='END'
        if review and k in ('S','E'):
            return k
        if assistant and k in ("A","@"):
            with mouse_tracking(False):
                assistant(cursor)
            continue
        if files and k in ('F','U'):
            return k
        cursor = move(k, cursor, h, len(lines))
        col = min(col,len(lines[cursor]))
        if k in ('UP','DOWN','PGUP','PGDN','HOME','END'):
            left = min(left,col)
        if k in ('TAB','N','P') and hits:
            indexes = sorted(hits, reverse=k == 'P')
            cursor = next((i for i in indexes if (i < cursor if k == 'P' else i > cursor)), indexes[0])
            anchor = None
            marking = False
            col = hits[cursor][0][0]
            left = col-w//2
        if k in ('/','C','R'):
            if k == '/':
                if VT:
                    print('\033[?25h', end='')
                try:
                    with mouse_tracking(False):
                        query = input('\nFind > ')[:128]
                finally:
                    if VT:
                        print('\033[?25l', end='')
            elif k == 'C':
                case = not case
            else:
                regex = not regex
            try:
                hits = search(lines, query, case, regex)
                message = ''
                if hits:
                    cursor = min(hits)
                    anchor = None
                    marking = False
                    col = hits[cursor][0][0]
                    left = col-w//2
            except ValueError:
                hits, message = {}, 'Invalid regex or search timed out'


def plain_log_ai(slug,path,lines):
    if TTY and input('A Ask AI about this log | Enter back > ').strip().upper() in ('A','@'):
        import skill_ai
        skill_ai.log_session(slug,path,lines,0)


def view_logs(slugs, getkey=None, source=None, *, choose=False, full=False):
    source = source or (lambda: logs(slugs))
    try:
        entries = ordered(source())
        if not entries:
            print('No local session logs available.')
            return
        selected = entries[0]
        with screen():
            if choose:
                if VT or getkey:
                    selected = picker(entries, selected, getkey or key, 'Run history')
                    if not selected:
                        return
                else:
                    for number, (_, path) in enumerate(entries, 1):
                        print(number, path.name, read_log(path)[0])
                    value = input('Run number or Enter to return > ').strip()
                    if not re.fullmatch('[0-9]{1,9}', value) or not 1 <= int(value) <= len(entries):
                        return
                    selected = entries[int(value)-1]
            while True:
                slug, path = selected
                lines = read_log(path)
                title = f'{slug} / {path.name}'
                if getkey is None and not VT:
                    print(title, '| READ ONLY')
                    print(path.resolve())
                    print('\n'.join(lines if full else lines[-15:]))
                    plain_log_ai(slug,path,lines)
                    return
                def ask_ai(cursor):
                    import skill_ai
                    skill_ai.log_session(slug, path, lines, cursor)
                command = reader(title, lines, getkey or key, True, assistant=ask_ai, path=path.resolve())
                if not command:
                    return
                entries = ordered(source())
                if not entries:
                    return
                if selected not in entries:
                    selected = entries[0]
                if command == 'F':
                    selected = picker(entries, selected, getkey or key) or selected
    except (OSError, ValueError, OverflowError):
        print('Log unavailable. Reopen the viewer to refresh.')


if __name__ == '__main__':
    lines, term, case = json.load(sys.stdin)
    print(json.dumps(matches(lines, term, case, True)))
