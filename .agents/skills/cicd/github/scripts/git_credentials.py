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
from skill_vault import Vault, crypt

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


def save(host, account, token):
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
    item.write(account, token)


def stored(host):
    item = vault(host)
    if not item.path.exists():
        return None
    try:
        return item.read()
    except (OSError, ValueError, subprocess.SubprocessError):
        raise ValueError('Cannot unlock provider token. Use K to review storage or replace it.') from None


def git_command(args, url):
    """Pass the helper location to Git. No secret in argv, environment or URL."""
    u = urlsplit(url)
    if (u.scheme!='https' or u.netloc not in SITES or not vault(u.netloc).path.exists()
            or not args or args[0]!='git'):
        return args
    helper = '!'+shlex.join([Path(sys.executable).as_posix(),'-I','-B',
                             Path(__file__).resolve().as_posix(),u.netloc])
    # Reset all previous helpers so approval cannot copy the token to another store.
    prefix = args[1:]
    if len(prefix)>=4 and prefix[:3] == ['-c','credential.helper=','-c'] and prefix[3].startswith('credential.helper='):
        prefix = prefix[4:]
    return ['git','-c','credential.helper=', '-c','credential.helper='+helper,*prefix]


def respond(host, operation, stream, output):
    if operation != 'get' or host not in SITES:
        return
    values = {}
    for line in stream:
        if not line.strip():
            break
        key, _, value = line.rstrip('\r\n').partition('=')
        values[key] = value
    if values.get('protocol') != 'https' or values.get('host') != host:
        return
    account = stored(host)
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
