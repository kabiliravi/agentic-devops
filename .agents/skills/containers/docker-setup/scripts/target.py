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
        return subprocess.run(*args, **kwargs)
    finally:
        for restore, handle, mode in modes:
            restore(handle, mode)


def probe(ssh, command, data=None):
    prompt = 'StrictHostKeyChecking=ask' in ssh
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
    if 'StrictHostKeyChecking=yes' in initial and sys.stdin.isatty() and sys.stderr.isatty():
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
        if not isinstance(data, dict) or data.get('mode') not in ('S', 'K', 'L'):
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


def remote(folder, hint, with_key=False):
    if not shutil.which('ssh'):
        print('Install the OpenSSH client on this machine first.')
        return
    print('Use the SSH address of the Linux or Windows machine running the build.')
    last = saved_target(folder, hint)
    print('Host, port and login are saved for this skill. F at target selection forgets them.')
    default = last.get('host', hint)
    host = input(f'SSH host [{default}] > ' if default else 'SSH host > ').strip() or default
    if not host or host == '-':
        return
    if host != last.get('host'):
        last = {}
    port, user = last.get('port', '22'), last.get('user', '')
    connection(host, port, user or 'placeholder')
    checkpoint(folder, hint, 'K' if with_key else 'S', host, port, user)
    selected = input(f'Port [{port}] > ').strip() or port
    if selected != port:
        user = ''
    port = selected
    connection(host, port, user or 'placeholder')
    checkpoint(folder, hint, 'K' if with_key else 'S', host, port, user)
    user = input(f'SSH account [{user}] (- cancels) > ' if user else
                 'SSH account (blank cancels) > ').strip() or user
    if not user or user == '-':
        return
    identity = None
    if with_key:
        identity = input('Local SSH login key file (blank cancels, never paste the key) > ').strip().strip('"')
        if not identity:
            return
    ssh = connection(host, port, user, identity)
    checkpoint(folder, hint, 'K' if with_key else 'S', host, port, user)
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
    print('Verify against inventory. This opens an interactive session and may stage temporary skill files.')
    if input('Type the detected hostname to continue (Enter cancels) > ').strip() != name:
        print('Cancelled. No setup sent.')
        return
    if folder.name == 'python' and (folder/'scripts/unix.sh').exists():
        bootstrap(ssh, system, folder)
        return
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


def select_target(entry, local, dependencies=None, launch=None):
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
        rows = [('S', 'SSH Linux / Windows'), ('K', 'SSH with a specific login key'), ('L', 'This machine ' + platform.node())]
        if folder.name=='linux-server-admin':
            rows.append(('A','Create or verify a deployment service account on Linux'))
            rows.append(('E','Authorize or test an existing SSH key'))
        rows.append(('@', 'AI help / customize'))
        rows += [(key, 'Set up ' + name) for key, name in (dependencies or {}).items()]
        last = saved_target(folder, hint)
        if last:
            description = 'local ' + platform.node() if last['mode'] == 'L' else (
                'SSH ' + last['host'] + ':' + last['port'])
            rows += [('R', 'Resume ' + description + ' (review defaults)'),
                     ('F', 'Forget saved target and SSH account')]
        if console:
            rows.append(('Z', 'Local logs'))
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
        if choice == 'L':
            if hint and input('Confirm this machine is the Jenkins target. Type LOCAL > ') != 'LOCAL':
                continue
            checkpoint(folder, hint, 'L', last.get('host', ''), last.get('port', '22'), last.get('user', ''))
            return local()
        if choice in ('S', 'K'):
            try:
                if choice == 'K':
                    remote(folder, hint, with_key=True)
                else:
                    remote(folder, hint)
            except (ConnectionError, ValueError) as exc:
                print(exc)
            except (OSError, subprocess.SubprocessError):
                print('Transport incomplete. Verify SSH access and target state before retrying.')
            return
        print('Choose S, K, L or X.')
