# SPDX-License-Identifier: GPL-3.0-only
"""Read-only Linux inventory and a native Debian Community Server installer."""
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import socket
import subprocess
import time
from urllib.request import urlopen

KEY = Path('/usr/share/keyrings/mongodb-server-9.asc')
SOURCE = Path('/etc/apt/sources.list.d/mongodb-org-9.0.list')
KEY_URL = 'https://pgp.mongodb.com/server-9.asc'
REPO = (f'deb [arch=amd64 signed-by={KEY}] https://repo.mongodb.org/apt/debian '
        'trixie/mongodb-org/9.0 main\n')
PING = 'quit(db.adminCommand({ping:1}).ok === 1 ? 0 : 1)'


def query(*args):
    result = subprocess.run(args, capture_output=True, text=True, timeout=15)
    return result.returncode, result.stdout.strip()


def inventory():
    info = platform.freedesktop_os_release()
    print(socket.gethostname(), info.get('PRETTY_NAME'), platform.machine())
    binary = shutil.which('mongod')
    shell = shutil.which('mongosh') or shutil.which('mongo')
    state = 'unknown'
    if shutil.which('systemctl') and Path('/run/systemd/system').is_dir():
        code, load = query('systemctl','show','mongod.service','--property=LoadState','--value')
        if code in (0, 4) and load == 'not-found':
            state = 'missing'
        elif not code and load == 'loaded':
            code, active = query('systemctl','show','mongod.service','--property=ActiveState','--value')
            if not code:
                state = active
    print('mongod.service', state, '| server', binary or 'not on PATH', '| shell', shell or 'missing')
    if binary:
        print(query(binary,'--version')[1].splitlines()[:1])
    from db_listener import auth_endpoint
    host,port = auth_endpoint('mongodb')
    with socket.socket() as sock:
        sock.settimeout(2)
        occupied = sock.connect_ex((host,port)) == 0
    from mongo_tls import managed
    tls = managed(host,port)
    flags = ['--tls','--tlsCAFile',tls['tlsCAFile']] if tls else []
    healthy = bool(occupied and shell and query(shell,'--norc','--quiet','--host',
                   host,'--port',str(port),*flags,'--eval',PING)[0] == 0)
    print(f'{host}:{port}', 'ping passed' if healthy else
          'listener present, ping unverified' if occupied else 'closed')
    if info.get('ID') == 'debian' and info.get('VERSION_ID') == '13':
        print('Debian 13 installation target: MongoDB Community 9.0 amd64 via signed APT.')
    return binary, shell, state == 'active', occupied, healthy, state


def plan(state):
    binary, shell, active, occupied, healthy, service = state
    if healthy:
        print('MongoDB already responds. Confirm server identity before reuse.')
        return
    if service == 'unknown':
        raise ValueError('Check systemd access on this host before making changes.')
    if occupied and not binary and not active:
        raise ValueError('Identify the existing configured listener before installing anything.')
    if not shell and (binary or active):
        return 'shell'
    if occupied or active:
        raise ValueError('Check the listener, bind address and mongod logs before retrying.')
    if service == 'inactive':
        return 'start'
    if service != 'missing' or binary:
        raise ValueError('Inspect the existing installation with systemctl status mongod.')
    if any(Path(p).exists() for p in ('/etc/mongod.conf','/var/lib/mongodb','/data/db')):
        raise ValueError('Existing MongoDB configuration or data found. Review and back it up first.')
    return 'install'


def run(*args, data=None):
    print('$', shlex.join(args), flush=True)
    command = list(args) if os.geteuid() == 0 else ['/usr/bin/sudo', '--', *args]
    result = subprocess.run(command, input=data)
    if result.returncode:
        raise ValueError('Command failed. Check the output and reconcile pending changes.')


def packages(shell_only):
    # Never replace an existing operator-managed key or repository definition.
    if SOURCE.is_symlink() or KEY.is_symlink():
        raise ValueError('Review linked APT files manually.')
    if SOURCE.exists() and SOURCE.read_text().strip() != REPO.strip():
        raise ValueError('Existing APT source differs. Review it before proceeding.')
    if not SOURCE.exists():
        parts = Path('/etc/apt/sources.list.d')
        files = [Path('/etc/apt/sources.list'), *parts.glob('*.list'), *parts.glob('*.sources')]
        if any(p.is_file() and 'repo.mongodb.org/apt/debian' in p.read_text() for p in files):
            raise ValueError('Existing MongoDB APT source found. Review it before adding another.')
    if not KEY.exists():
        with urlopen(KEY_URL, timeout=25) as response:
            key = response.read(65536)
            if response.geturl() != KEY_URL or not key.startswith(b'-----BEGIN PGP PUBLIC KEY BLOCK-----'):
                raise ValueError('Unexpected signing key response. No key installed.')
        run('/usr/bin/install','-m','0644','/dev/stdin',str(KEY),data=key)
    if not SOURCE.exists():
        run('/usr/bin/install','-m','0644','/dev/stdin',str(SOURCE),data=REPO.encode())
    run('/usr/bin/apt-get','-o','APT::Update::Error-Mode=any','update')
    packages = ['mongodb-mongosh']
    if not shell_only:
        code, listing = query('/usr/bin/apt-cache','madison','mongodb-org-server')
        version = re.search(r'\|\s*(9\.0\.[0-9]+)\s*\|\s*https://repo\.mongodb\.org/apt/debian\s+trixie/mongodb-org/9\.0/',listing)
        if code or not version:
            raise ValueError('No signed trixie MongoDB 9.0 server candidate. Check APT sources.')
        packages.insert(0,'mongodb-org-server='+version[1])
    run('/usr/bin/apt-get','--simulate','--no-remove','install',*packages)
    if input('Review packages and disk usage. Type INSTALL to continue: ') != 'INSTALL':
        print('Package install cancelled. Repository configuration retained for review.')
        return False
    run('/usr/bin/apt-get','--no-remove','install',*packages)
    return True


def setup(ui, state):
    action = plan(state)
    if not action:
        return
    if action != 'start':
        info = platform.freedesktop_os_release()
        if (info.get('ID'), info.get('VERSION_ID'), platform.machine()) != ('debian','13','x86_64'):
            raise ValueError('Automatic Linux package setup supports Debian 13 x86_64 only.')
        if action == 'install' and 'avx' not in Path('/proc/cpuinfo').read_text().split():
            raise ValueError('Expose AVX to this VM before installing MongoDB.')
        print('Configure signed APT source if absent:', REPO, 'Key:', KEY_URL)
        print('Update APT and simulate installation of', 'mongosh only' if action == 'shell'
              else 'MongoDB 9.0 server and mongosh. Start mongod for loopback development.')
    else:
        print('Start existing mongod.service. Check /etc/mongod.conf, binding and backups first.')
    if os.geteuid() and not Path('/usr/bin/sudo').is_file():
        raise ValueError('Use an authorized administrator with sudo on this host.')
    print('To roll back, stop only a newly started service. Preserve data and prior APT configuration.')
    if input('Development host only. Type APPLY to proceed: ') != 'APPLY':
        return
    if inventory() != state:
        raise ValueError('Host changed. Review again.')
    ui.remember('pending', True)
    if action != 'start' and not packages(action == 'shell'):
        return
    if action != 'shell':
        if action == 'install':
            run('/usr/bin/systemctl','daemon-reload')
        run('/usr/bin/systemctl','start','mongod.service')
    for _ in range(10):
        status = inventory()
        if status[4] and (action == 'shell' or status[2]):
            ui.remember('pending',False)
            print('Verified MongoDB ping. Boot settings were not explicitly changed.')
            return
        time.sleep(1)
    print('Not verified. Check systemctl status mongod and the local listener before retrying.')
