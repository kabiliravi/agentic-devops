"""Run reviewed skill files on one confirmed Linux or Windows SSH host."""
import base64
import hashlib
import io
import json
import tempfile
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import subprocess
import sys
import zipfile
from skill_progress import busy
from skill_vault import ssh_login, ssh_options, ssh_verified

HOST = re.compile(r'[a-zA-Z0-9_:][a-zA-Z0-9_.:-]{0,252}')
USER = re.compile(r'[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}')
OPTIONS = ['-o', 'StrictHostKeyChecking=yes', '-o', 'ForwardAgent=no',
           '-o', 'ClearAllForwardings=yes', '-o', 'ConnectTimeout=12',
           '-o', 'ServerAliveInterval=20', '-o', 'ServerAliveCountMax=3']


def connection(host, port, user, identity=None):
    if not HOST.fullmatch(host) or not USER.fullmatch(user):
        raise ValueError('Invalid host or account. Use a trusted SSH alias for complex names.')
    if not re.fullmatch('[0-9]{1,5}', port) or not 1 <= int(port) <= 65535:
        raise ValueError('Expected an SSH port from 1 to 65535.')
    options = []
    if identity:
        path = Path(identity).expanduser().resolve()
        if not path.is_file() or path.suffix.lower() == '.pub':
            raise ValueError('Select an existing private login key file.')
        options = ['-i', str(path), '-o', 'IdentitiesOnly=yes']
    return ['ssh', *OPTIONS, *options, '-p', port, '-l', user, host]


def console_modes():
    """OpenSSH for Windows can change the shared console even on login failure."""
    if os.name != 'nt':
        return []
    import ctypes
    import msvcrt
    kernel = ctypes.windll.kernel32
    modes = []
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
            mode = ctypes.c_ulong()
            if kernel.GetConsoleMode(handle, ctypes.byref(mode)):
                modes.append((kernel.SetConsoleMode, handle, mode.value))
        except (AttributeError, ValueError, OSError):
            continue
    return modes


def run_ssh(*args, **kwargs):
    modes = console_modes()
    try:
        return subprocess.run(*args, **kwargs, **ssh_options())
    finally:
        for restore, handle, mode in modes:
            restore(handle, mode)


def probe(ssh, command, data=None):
    prompt = 'StrictHostKeyChecking=ask' in ssh
    with busy('Checking SSH target',prompt=not bool(ssh_options())):
        result = run_ssh([*ssh[:-1], '-T', ssh[-1], command], input=data,
                         stdin=None if prompt or data is not None else subprocess.DEVNULL,
                         stdout=subprocess.PIPE, timeout=90)
    if result.returncode == 255:
        raise ConnectionError('SSH failed. Check host key, account, port and SSH service.')
    if result.returncode:
        return ''
    return result.stdout.decode('ascii', 'replace').strip()


def identify(ssh):
    # Only the first read-only probe may ask the operator to enroll a new key.
    initial = ssh.copy()
    if not ssh_options() and 'StrictHostKeyChecking=yes' in initial and sys.stdin.isatty() and sys.stderr.isatty():
        print('First connection? Compare the SHA256 fingerprint with the VM console before accepting.')
        print('Linux: ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub')
        print(r'Windows: ssh-keygen -lf C:\ProgramData\ssh\ssh_host_ed25519_key.pub')
        print('Use the matching key type. Cancel on mismatch. Approval saves the key in known_hosts.', flush=True)
        initial[initial.index('StrictHostKeyChecking=yes')] = 'StrictHostKeyChecking=ask'
    system = probe(initial, 'uname -s')
    if system == 'Linux':
        name = probe(ssh, 'hostname')
    elif (not system or system.startswith(('MINGW', 'MSYS', 'CYGWIN'))) and 'Windows' in probe(ssh, 'cmd.exe /d /c ver'):
        system = 'Windows'
        name = probe(ssh, 'hostname.exe')
    else:
        raise ValueError('Expected Linux or Windows OpenSSH. Check the login shell.')
    if not HOST.fullmatch(name):
        raise ValueError('Could not verify a single hostname. Check the login banner.')
    return system, name


def interactive(ssh, command):
    status = run_ssh([*ssh[:-1], '-tt', ssh[-1], command]).returncode
    if status == 42:
        print('Reconnect with an authorized administrator account.')
    if status:
        raise ConnectionError('Session incomplete. Check the target and package state before retrying.')


def bootstrap(ssh, system, folder):
    if system == 'Windows':
        source = (folder/'scripts/windows.ps1').read_text('utf8')
        command = 'powershell.exe -NoProfile -EncodedCommand ' + base64.b64encode(
            source.encode('utf-16le')).decode('ascii')
    else:
        source = (folder/'scripts/unix.sh').read_text('utf8')
        if "'" in source:
            raise ValueError('Unexpected quoting in Python helper.')
        command = "sh -c '" + source + "'"
    interactive(ssh, command)
    ssh_verified()


def interpreter(ssh, system):
    candidates = ('py -3', 'python', 'python3') if system == 'Windows' else (
        'python3', 'python3.14', 'python3.13', 'python3.12', 'python3.11', 'python3.10', 'python')
    for exe in candidates:
        check = exe + """ -I -B -c "import sys;print(int(sys.version_info >= (3,10)))" """
        if probe(ssh, check) == '1':
            return exe


def bundle(folder):
    """Exclude checkout metadata, logs, saved state and arbitrary workspace files."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w', zipfile.ZIP_DEFLATED) as archive:
        shared = Path(__file__).resolve().parent/'enterprise_ai.py'
        if shared.is_file() and not (folder/'scripts/enterprise_ai.py').exists() and shared.resolve()==shared:
            archive.write(shared, 'scripts/enterprise_ai.py')
        common = Path(__file__).resolve().parent
        guide = common/'README.md' if common.name == 'common' else next(
            (d/'common/README.md' for d in common.parents if d.name == 'skills'),
            common/'provider-help.md')
        if guide.is_file() and guide.resolve() == guide and guide.stat().st_size <= 524288:
            archive.write(guide, 'scripts/provider-help.md')
        if folder.name == 'docker-setup' and 'SKILL_BIND_HINTS' in os.environ:
            # Data only. Never put private keys, approvals or commands in the handoff.
            hints = json.loads(os.environ['SKILL_BIND_HINTS'])
            if not isinstance(hints, dict) or any(
                    not isinstance(v, str) or not (
                        (k in ('host', 'user', 'image') and re.fullmatch('[a-zA-Z0-9_./:@-]{1,255}', v))
                        or (k == 'fingerprint' and re.fullmatch('SHA256:[A-Za-z0-9+/]{43}', v)))
                    for k, v in hints.items()):
                raise ValueError('Invalid Docker repair suggestions.')
            archive.writestr('bind-hints.json', json.dumps(hints))
        sources = [p for p in (folder/'scripts').glob('*.py') if not p.name.startswith('test')]
        plan = folder/'references/plan.md'
        if plan.is_file():
            sources.append(plan)
        for guide in ('SKILL.md','README.md'):
            if (folder/guide).is_file():
                sources.append(folder/guide)
        if folder.name == 'apache-php-cgi-setup' and (folder/'scripts/phase.py').is_file():
            sources.extend([folder/'scripts/install-php-cgi.sh', folder/'templates/php-cgi.conf'])
        for path in sources:
            if path.resolve() != path or not path.is_file():
                raise ValueError('Refusing linked skill files.')
            archive.write(path, str(path.relative_to(folder)))
    if len(data.getvalue()) > 2 * 1024 * 1024:
        raise ValueError('Review large skill payloads before remote use.')
    return data.getvalue()


def python_command(exe, code):
    # Fixed Python code encoded for cmd, PowerShell and POSIX login shells.
    text = base64.b64encode(code.encode('utf8')).decode('ascii')
    return f"""{exe} -I -B -c "import base64;exec(base64.b64decode('{text}'))" """


def transfer(ssh, exe, name, folder):
    with busy('Preparing remote skill'):
        raw = bundle(folder)
    digest = hashlib.sha256(raw).hexdigest()
    filename = '.skill-' + secrets.token_hex(12) + '.zip'
    init = f"""import base64, hashlib, os, pathlib, socket, sys
if socket.gethostname().lower() != {name.lower()!r}:
    sys.exit('Hostname changed. Stopping.')
p = pathlib.Path.home() / {filename!r}
def verify(data):
    if hashlib.sha256(data).hexdigest() != '{digest}':
        sys.exit('Transfer verification failed.')
"""
    upload = init + """data = base64.b64decode(sys.stdin.buffer.read())
verify(data)
with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as stream:
    stream.write(data)
print('STAGED')
"""
    execute = init + f"""import io, subprocess, tempfile, zipfile
data = p.read_bytes()
verify(data)
p.unlink()
with tempfile.TemporaryDirectory(prefix='skill-run-') as tmp:
    work = pathlib.Path(tmp) / {folder.name!r}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(work)
    env = dict(os.environ, SKILL_RETURN_TO='caller', SKILL_REMOTE_STAGE='1')
    sys.exit(subprocess.call([sys.executable, '-B', '-E', '-s', 'scripts/cli.py', '--on-target'],
                             cwd=work, env=env))
"""
    print('Temporary archive in remote home:', filename)
    try:
        if probe(ssh, python_command(exe, upload), base64.b64encode(raw)) != 'STAGED':
            raise ConnectionError('Upload failed. Verify home directory permissions.')
        interactive(ssh, python_command(exe, execute))
    except (OSError, subprocess.SubprocessError, KeyboardInterrupt):
        print('If interrupted, inspect the named archive and skill-run- temp directory on the target.')
        raise


def setup_root(folder, name):
    root = next((p for p in folder.parents if p.name == 'skills'), None)
    if not root:
        return None
    category = 'containers' if name == 'docker-setup' else 'frameworks'
    if (root/category/name/'scripts/cli.py').is_file() or (root/name/'scripts/cli.py').is_file():
        return root
    if root.parent.name != '.agents':
        return None
    sibling = root.parents[2]/'agentic-devops/.agents/skills'
    if sibling.resolve() == sibling and (sibling/category/name/'scripts/cli.py').is_file():
        print('Companion setup from', sibling)
        if input('Type TRUST to use this checkout for setup > ') == 'TRUST':
            return sibling
    return None


def target_file(folder, hint):
    home = Path.home()/'.local/state/skill-cli'/folder.name
    suffix = '-' + hashlib.sha256(hint.encode()).hexdigest()[:16] if hint else ''
    return home/('target' + suffix + '.json')


def saved_target(folder, hint):
    path = target_file(folder, hint)
    try:
        if path.is_symlink() or path.stat().st_size > 2048:
            return {}
        data = json.loads(path.read_text('utf8'))
        if not isinstance(data, dict) or data.get('mode') not in ('S', 'K', 'L', 'U', 'W', 'V', 'B'):
            return {}
        host, port, user = (data.get(k, '') for k in ('host', 'port', 'user'))
        if not all(isinstance(x, str) for x in (host, port, user)):
            return {}
        if host:
            connection(host, port or '22', user or 'placeholder')
            return dict(mode=data['mode'], host=host, port=port or '22', user=user)
        return {'mode': 'L'} if data['mode'] == 'L' else {}
    except (ValueError, OSError):
        return {}


def checkpoint(folder, hint, mode, host='', port='22', user=''):
    path = target_file(folder, hint)
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if path.parent.is_symlink() or (os.name != 'nt' and (
                path.parent.stat().st_uid != os.getuid() or path.parent.stat().st_mode & 0o077)):
            raise OSError
        with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf8') as stream:
            json.dump(dict(mode=mode, host=host, port=port, user=user), stream)
        os.replace(stream.name, path)
    except OSError:
        print('Cannot save target. Check private state directory permissions.')


def prompt_value(label, default="", *, confirm=False):
    """Tab inserts a known value. Only non-confirmation prompts accept a blank default."""
    text = f"{label} [{default}]" if default else label
    if default and sys.stdin.isatty() and sys.stdout.isatty():
        try:
            import skill_ui as controls
        except ImportError:
            import ui as controls
        if controls.TTY:
            print(text+" [Tab fills] > ", end="", flush=True)
            buf = ""
            while True:
                k = controls.key()
                if k in ("BACK","MAIN","SERVICE"):
                    print()
                    raise ValueError("Cancelled.")
                if k == "ENTER":
                    print()
                    return buf.strip() or ("" if confirm else default)
                if k == "TAB" and default.startswith(buf):
                    print(default[len(buf):], end="", flush=True)
                    buf = default
                elif k == "BS" and buf:
                    buf = buf[:-1]
                    print("\b \b", end="", flush=True)
                elif len(k)==1 and k.isprintable():
                    buf += k
                    print(k, end="", flush=True)
    return input(text+" > ").strip() or ("" if confirm else default)


# The remote terminal stays in raw mode only while receiving the verified archive.
# Validate the remote identity frame before sending the bundle.
SESSION_RECEIVER = """import base64, hashlib, io, os, platform, socket, subprocess, sys, tempfile, zipfile
from pathlib import Path
if sys.version_info < (3,10) or platform.system() != expected:
    sys.exit("Check selected OS and Python 3.10+.")
name = socket.gethostname()
if expected == "Windows":
    # Windows OpenSSH runs the skill in a console. Read without echo or line editing.
    import msvcrt
    print("\\n"+marker+name, flush=True)
    body = bytes(ord(msvcrt.getwch()) for _ in range(length))
else:
    import fcntl, struct, termios, tty
    fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))
    original = termios.tcgetattr(0)
    try:
        tty.setraw(0)
        print("\\n"+marker+name, flush=True)
        body = sys.stdin.buffer.read(length)
    finally:
        termios.tcsetattr(0, termios.TCSANOW, original)
data = base64.b64decode(body, validate=True)
if len(body)!=length or hashlib.sha256(data).hexdigest()!=digest or socket.gethostname()!=name:
    sys.exit("Transfer or host verification failed.")
with tempfile.TemporaryDirectory(prefix="skill-run-") as tmp:
    work = Path(tmp)/slug
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(work)
    env = dict(os.environ, SKILL_RETURN_TO="caller", SKILL_REMOTE_STAGE="1")
    sys.exit(subprocess.call([sys.executable,"-B","-E","-s","scripts/cli.py","--on-target"],cwd=work,env=env))
"""


def relay(proc):
    """Forward interactive terminal input after staging, keeping SSH authentication native."""
    import threading
    # SSH may reset Windows output flags during authentication, after UI startup.
    if os.name == "nt":
        import ctypes
        import msvcrt
        kernel = ctypes.windll.kernel32
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdout.fileno()))
        mode = ctypes.c_ulong()
        def enable_vt():
            return kernel.GetConsoleMode(handle, ctypes.byref(mode)) and (
                (mode.value & 5)==5 or kernel.SetConsoleMode(handle, mode.value | 5))

    def output():
        pending = b""
        first = True
        while True:
            if first:
                with busy('Starting remote menu'):
                    chunk = proc.stdout.read1(16384)
                first = False
            else:
                chunk = proc.stdout.read1(16384)
            if not chunk:
                return
            # Recheck after blocking reads. SSH can reset flags during upload.
            if os.name == "nt" and (pending or not enable_vt()):
                chunk = pending + chunk
                tail = re.search(rb"\x1b(?:\[[0-?]*[ -/]*)?$",chunk)
                pending = tail.group() if tail else b""
                chunk = re.sub(rb"\x1b\[[0-?]*[ -/]*[@-~]",b"",chunk[:len(chunk)-len(pending)])
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
    reader = threading.Thread(target=output, daemon=True)
    reader.start()
    if os.name == "nt":
        import msvcrt
        import time
        special = dict(zip("HPMKGORISQ", ("[A","[B","[C","[D","[H","[F","[2~","[5~","[3~","[6~")))
        special.update(dict(zip(map(chr,range(59,69)),("OP","OQ","OR","OS","[15~","[17~","[18~","[19~","[20~","[21~"))))
        while proc.poll() is None:
            if not msvcrt.kbhit():
                time.sleep(.01)
                continue
            ch = msvcrt.getwch()
            if ch in ("\0","\xe0"):
                suffix = special.get(msvcrt.getwch())
                if not suffix:
                    continue
                ch = "\x1b"+suffix
            proc.stdin.write(ch.encode("utf8","replace"))
            proc.stdin.flush()
    else:
        import select, termios, tty
        fd = sys.stdin.fileno()
        original = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while proc.poll() is None:
                if select.select([fd],[],[],.1)[0]:
                    chunk = os.read(fd,4096)
                    if not chunk:
                        break
                    proc.stdin.write(chunk)
                    proc.stdin.flush()
        finally:
            termios.tcsetattr(fd,termios.TCSADRAIN,original)
    reader.join(timeout=2)


def ssh_session(ssh, folder, *, windows=False):
    """One OpenSSH process for identity, upload and interaction. Optional user-bound encrypted login."""
    system, exe = ("Windows", "python") if windows else ("Linux", "python3")
    with busy('Preparing remote skill'):
        raw = bundle(folder)
    body = base64.b64encode(raw)
    marker = "SKILL-"+secrets.token_hex(12)+" "
    cols, rows = shutil.get_terminal_size()
    code = (f"expected={system!r}; marker={marker!r}; length={len(body)}; digest={hashlib.sha256(raw).hexdigest()!r}; "
            f"slug={folder.name!r}; rows={rows}; cols={cols}\n"+SESSION_RECEIVER)
    args = ssh.copy()
    if not ssh_options() and sys.stdin.isatty() and sys.stderr.isatty():
        print("New host? Compare its SSH fingerprint with trusted inventory before accepting.")
        args[args.index("StrictHostKeyChecking=yes")] = "StrictHostKeyChecking=ask"
    print(f"One {system} SSH connection. Privilege elevation may require separate approval.",flush=True)
    modes = console_modes()
    try:
        with subprocess.Popen([*args[:-1],"-tt",args[-1],python_command(exe,code)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, **ssh_options()) as proc:
            import threading
            startup = threading.Timer(150, proc.kill)
            startup.daemon = True
            startup.start()
            try:
                with busy('Connecting to SSH server',prompt=not bool(ssh_options())):
                    name = None
                    for _ in range(64):
                        line = proc.stdout.readline(2048)
                        if not line:
                            break
                        if line.startswith(marker.encode()):
                            startup.cancel()
                            name = line[len(marker):].strip().decode("ascii","replace")
                            if not HOST.fullmatch(name):
                                raise ValueError("Invalid daemon hostname.")
                            break
                if not name:
                    raise ConnectionError(f"Check {system} SSH access, terminal support and {exe} 3.10+. Use B for bootstrap.")
                print(f"{folder.name} on {name} ({system}) via {ssh[-2]}@{ssh[-1]}")
                ssh_verified()
                with busy('Uploading remote skill'):
                    proc.stdin.write(body)
                    proc.stdin.flush()
                relay(proc)
                if proc.wait(timeout=5):
                    raise ConnectionError("Remote session stopped. Verify target state before retrying.")
                return
            finally:
                startup.cancel()
                if proc.poll() is None:
                    proc.kill()
    finally:
        for restore, handle, mode in modes:
            restore(handle, mode)


def remote(folder, hint, with_key=False, *, mode=None):
    mode = mode or ('K' if with_key else 'S')
    with_key = mode in ('K', 'V')
    if not shutil.which('ssh'):
        print('Install the OpenSSH client on this machine first.')
        return
    print('Enter the SSH address of the selected target.')
    last = saved_target(folder, hint)
    print('Host, port and login are saved for this skill. F at target selection forgets them.')
    default = last.get('host', hint)
    host = prompt_value('SSH host', default)
    if not host or host == '-':
        return
    if host != last.get('host'):
        last = {}
    port, user = last.get('port', '22'), last.get('user', '')
    connection(host, port, user or 'placeholder')
    checkpoint(folder, hint, mode, host, port, user)
    selected = prompt_value('Port', port)
    if selected != port:
        user = ''
    port = selected
    connection(host, port, user or 'placeholder')
    checkpoint(folder, hint, mode, host, port, user)
    user = prompt_value('SSH account (- cancels)', user)
    if not user or user == '-':
        return
    identity = None
    if with_key:
        identity = input('Local SSH login key file (blank cancels, never paste the key) > ').strip().strip('"')
        if not identity:
            return
    ssh = connection(host, port, user, identity)
    checkpoint(folder, hint, mode, host, port, user)
    with ssh_login(host, port, user, enabled=not with_key):
        if ssh_options():
            ssh[1:1] = ['-F','none','-o','PreferredAuthentications=password',
                        '-o','NumberOfPasswordPrompts=1']
        return connected(ssh,folder,mode,host,port,user)


def connected(ssh,folder,mode,host,port,user):
    if folder.name == 'python' and (folder/'scripts/unix.sh').is_file():
        # Native helpers display the hostname and check privileges inside this session.
        return bootstrap(ssh, 'Windows' if mode in ('W', 'V') else 'Linux', folder)
    if mode in ('W', 'V'):
        return ssh_session(ssh, folder, windows=True)
    if mode != 'B':
        return ssh_session(ssh, folder)
    while True:
        try:
            system, name = identify(ssh)
            break
        except ConnectionError:
            print('SSH connection failed. Check the host key, login, port and SSH service.')
            print('For a changed key, stop and verify with the server administrator.')
            if not sys.stdin.isatty() or input('R to retry the same host after verification, Enter to cancel > ').strip().upper() != 'R':
                return
    print(f'{folder.name} on {name} ({system}) via {user}@{host} port {port}')
    ssh_verified()
    exe = interpreter(ssh, system)
    if not exe:
        root = setup_root(folder, 'python')
        python = root/'frameworks/python' if root else None
        if python and not python.exists():
            python = python.parents[1]/'python'
        if not python or not (python/'scripts/unix.sh').is_file():
            print('Install Python 3.10+ on the remote host, then reconnect.')
            return
        if input('Python missing. Type SETUP for the Python installer on this SSH host > ') != 'SETUP':
            return
        bootstrap(ssh, system, python)
        exe = interpreter(ssh, system)
        if not exe:
            print('Python unavailable on SSH PATH. Check the installation in a new login.')
            return
    transfer(ssh, exe, name, folder)


def select_target(entry, local, dependencies=None, launch=None, *, browser=None):
    folder = Path(entry).resolve().parents[1]
    if sys.argv[1:] == ['--on-target']:
        if dependencies:
            print('Run prerequisite setup from the original target selector, then reconnect.')
            dependencies.clear()
        return local()
    hint = os.getenv('SKILL_JENKINS_HOST', '')
    if not HOST.fullmatch(hint):
        hint = ''
    terminal = sys.stdin.isatty() and sys.stdout.isatty()
    try:
        import skill_ui as console
    except ImportError:
        console = None
        if (folder/'scripts/ui.py').is_file():
            import ui as console
    while True:
        if hint:
            print('Jenkins URL host:', hint, '| Verify the actual executor. Override proxies or tunnel aliases.')
        rows = [('S', 'Linux SSH | one connection, python3 3.10+'),
                ('K', 'Linux SSH with a specific login key')]
        if folder.name == 'python':
            rows = [('S', 'Unix SSH | Python bootstrap'), ('K', 'Unix SSH with a login key'),
                    ('W', 'Windows SSH | Python bootstrap'), ('V', 'Windows SSH with a login key')]
        elif not (folder.name == 'docker-setup' and 'SKILL_BIND_HINTS' in os.environ):
            rows.extend([('W', 'Windows SSH | one connection, python 3.10+'),
                         ('V', 'Windows SSH with a specific login key'),
                         ('B', 'Bootstrap / compatibility | multiple SSH connections')])
        if folder.name=='linux-server-admin':
            rows.append(('A','Create or verify a deployment service account on Linux'))
            rows.append(('E','Authorize or test an existing SSH key'))
        if folder.name == 'docker-setup' and 'SKILL_BIND_HINTS' in os.environ:
            rows[0] = ('S','Linux SSH | one connection for this repair')
        elif folder.name != 'python':
            rows.append(('U','Linux SSH | one connection with python3 3.10+'))
        rows.insert(0, ('L', 'This machine ' + platform.node()))
        rows.append(('@', 'AI help / customize'))
        rows += [(key, 'Set up ' + name) for key, name in (dependencies or {}).items()]
        last = saved_target(folder, hint)
        if last:
            mode = last['mode']
            if mode == 'L':
                description = 'local ' + platform.node()
            else:
                system = 'Unix' if folder.name == 'python' else 'Linux'
                if mode in ('W', 'V'):
                    system = 'Windows'
                elif mode == 'B':
                    system = 'Bootstrap'
                description = system + ' SSH ' + last['host'] + ':' + last['port']
            rows.insert(0, ('R', 'Resume ' + description + ' (review defaults)'))
            rows.append(('F', 'Forget saved target and SSH account'))
        if console:
            rows.append(('Z', 'Local logs'))
        if browser:
            if folder.name=='mongodb':
                rows.insert(0, ('T', 'Troubleshoot MongoDB from this machine | DNS, TCP, TLS and ping'))
            rows.insert(0, ('C', 'Connection explorer | saved database connection strings'))
            rows.insert(0, ('J', 'Browse databases from this machine | cloud, container or server'))
        rows.append(('X', 'Back'))
        if terminal and console and hasattr(console, 'menu_key'):
            choice = console.menu_key(folder.name + ' / Select target',
                                      [(key, '>', label) for key, label in rows], console.key, folder=folder)
        else:
            print(folder.name + ' / Select target')
            for key, label in rows:
                print('  [' + key + '] ' + label)
            choice = input('Target (? + shortcut for help) > ').strip().upper()
            if choice.startswith('?') and console and hasattr(console, 'menu_help'):
                for code, label in rows:
                    if choice[1:] in ('', code):
                        console.menu_help('Select target', (code, '>', label), folder)
                continue
        if choice == 'A' and folder.name=='linux-server-admin' and console:
            import service_account
            service_account.linux(console)
            continue
        if choice == 'E' and folder.name=='linux-server-admin' and console:
            import ssh_access
            ssh_access.linux(console)
            continue
        if browser and folder.name=='mongodb' and choice=='T':
            browser('T')
            continue
        if browser and choice == 'C':
            browser('K')
            continue
        if browser and choice == 'J':
            browser()
            continue
        if choice == '@':
            from skill_ai import help_session
            help_session(folder.name, folder)
            continue
        if dependencies and choice in dependencies:
            launch(dependencies[choice], hint)
            continue
        if choice in ('', 'X', 'BACK', 'MAIN'):
            return
        if choice in ('Z', 'LOG') and console:
            console.view_logs([folder.name])
            continue
        if choice == 'F' and last:
            target_file(folder, hint).unlink(missing_ok=True)
            continue
        if choice == 'R' and last:
            choice = last['mode']
            if choice == 'U' and folder.name=='docker-setup' and 'SKILL_BIND_HINTS' in os.environ:
                choice = 'S'
        if choice == 'L':
            if hint and prompt_value('Confirm this machine is the Jenkins target', 'LOCAL', confirm=True) != 'LOCAL':
                continue
            checkpoint(folder, hint, 'L', last.get('host', ''), last.get('port', '22'), last.get('user', ''))
            return local()
        if choice in ('S', 'K', 'U', 'W', 'V', 'B') and any(key==choice for key,_ in rows):
            try:
                remote(folder, hint, mode=choice)
            except (ConnectionError, ValueError) as exc:
                print(exc)
            except (OSError, subprocess.SubprocessError):
                print('Transport incomplete. Verify SSH access and target state before retrying.')
            return
        print('Choose a displayed target or X to return.')
