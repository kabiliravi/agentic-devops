# SPDX-License-Identifier: GPL-3.0-only
"""Protected user storage and a noninteractive, read-only Git credential helper."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
from urllib.parse import urlsplit

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from skill_vault import Vault, Expired, crypt, expiration, agent_lifetime

SITES = {'github.com', 'gitlab.com', 'bitbucket.org'}


def vault(host):
    if host not in SITES:
        raise ValueError('Unsupported credential origin.')
    item = Vault('Git provider', 'https://' + host)
    item.path = item.path.parent / 'git-providers' / item.path.name
    return item


def available(host):
    scope = vault(host).scope
    sample = b'local-storage-check'
    try:
        encrypted = crypt(sample,scope,False)
        return bool(encrypted and encrypted != sample and crypt(encrypted,scope,True)==sample)
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def save(host, account, token, until=None):
    item = vault(host)
    item.check()
    root = item.path.parent
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    item.check()
    if os.name == 'nt':
        # Apply an owner-only ACL to this dedicated directory before writing.
        tools = Path(os.environ['SystemRoot']) / 'System32'
        import csv
        identity = subprocess.check_output([str(tools/'whoami.exe'),'/user','/fo','csv','/nh'])
        sid = next(csv.reader([identity.decode('ascii','replace').strip()]))[-1]
        if not sid.startswith('S-1-'):
            raise OSError('Cannot determine Windows user.')
        subprocess.run([str(tools/'icacls.exe'),str(root),'/inheritance:r','/grant:r',
                        '*'+sid+':(OI)(CI)F'],capture_output=True,check=True)
    item.write(account, token, until)


def stored(host):
    item = vault(host)
    if os.getenv('SKILL_NO_VAULT')=='1' or not item.path.exists():
        return None
    try:
        return item.read()
    except Expired:
        raise ValueError('Provider login expired or has no date. Open Sign-in and choose N to replace or F to forget.') from None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise ValueError('Cannot unlock provider token. Use K to review storage or replace it.') from None


def windows_manager():
    if sys.platform != 'win32':
        return ''
    try:
        result = subprocess.run(['git','config','--system','--get','credential.helper'],
                                capture_output=True,text=True,timeout=4)
    except (OSError,subprocess.SubprocessError):
        return ''
    name = result.stdout.strip()
    return name if not result.returncode and name in ('manager','manager-core') else ''


def git_command(args, url):
    """Pass the helper location to Git. No secret in argv, environment or URL."""
    u = urlsplit(url)
    if u.scheme!='https' or not args or args[0]!='git':
        return args
    if os.getenv('SKILL_NO_VAULT')=='1':
        return args
    scope = u.netloc
    scoped = Vault('Git repository',url)
    if scoped.path.exists():
        scope = url
    elif u.netloc not in SITES:
        return args
    elif not vault(u.netloc).path.exists():
        # Respect Git Credential Manager's normal account scope for cloud remotes.
        # Keep the reset so arbitrary inherited helpers never receive credentials.
        if args[1:7]==['-c','credential.helper=','-c','credential.helper=wincred',
                       '-c','credential.useHttpPath=true']:
            manager = windows_manager()
            if manager:
                return [*args[:4],'credential.helper='+manager,*args[7:]]
        return args
    helper = '!'+shlex.join([Path(sys.executable).as_posix(),'-I','-B',
                             Path(__file__).resolve().as_posix(),scope])
    # Reset all previous helpers so approval cannot copy the token to another store.
    prefix = args[1:]
    if len(prefix)>=4 and prefix[:3] == ['-c','credential.helper=','-c'] and prefix[3].startswith('credential.helper='):
        prefix = prefix[4:]
    return ['git','-c','credential.helper=', '-c','credential.helper='+helper,*prefix]


def respond(host, operation, stream, output):
    url = urlsplit(host)
    scoped = url.scheme=='https' and bool(url.path)
    if operation != 'get' or os.getenv('SKILL_NO_VAULT')=='1' or (not scoped and host not in SITES):
        return
    values = {}
    for line in stream:
        if not line.strip():
            break
        key, _, value = line.rstrip('\r\n').partition('=')
        values[key] = value
    if values.get('protocol') != 'https' or values.get('host') != (url.netloc if scoped else host):
        return
    if scoped and values.get('path') != url.path.lstrip('/'):
        return
    account = Vault('Git repository',host).read() if scoped else stored(host)
    if account:
        username, token = account
        if host == 'bitbucket.org':
            username = 'x-bitbucket-api-token-auth'
        if values.get('username',username) == username:
            output.write('username='+username+'\npassword='+token+'\n\n')


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.stdout.isatty():
        sys.exit(1)
    try:
        respond(sys.argv[1],sys.argv[2],sys.stdin,sys.stdout)
    except (ValueError, OSError, subprocess.SubprocessError):
        sys.exit(1)
