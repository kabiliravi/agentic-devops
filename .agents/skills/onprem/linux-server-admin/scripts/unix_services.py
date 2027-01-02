# SPDX-License-Identifier: GPL-3.0-only
"""Reviewed changes with durable interruption markers and read-back."""
import os
from pathlib import Path
import platform
import re
import socket
import tarfile
import tempfile

from unix_inventory import binary, run
from skill_progress import busy



def private_destination(destination):
    meta = destination.stat()
    return not destination.is_symlink() and meta.st_uid == os.geteuid() and not meta.st_mode & 0o077


def backup(source, destination):
    if os.name != 'posix' or not source.is_dir() or source.is_symlink():
        raise ValueError('Choose a Unix host with readable Webmin configuration.')
    if not destination.is_absolute() or destination.resolve().is_relative_to(source.resolve()):
        raise ValueError('Choose an absolute private folder outside the configuration.')
    resolved = destination.resolve()
    if any((folder/'.git').exists() for folder in (resolved,*resolved.parents)):
        raise ValueError('Keep sensitive archives outside Git.')
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not private_destination(destination):
        raise ValueError('Use a private folder owned by this user with mode 0700.')
    def check(member):
        if not (member.isfile() or member.isdir()):
            raise ValueError('Link or special file encountered. Use the Webmin configuration backup module.')
        return member
    with tempfile.NamedTemporaryFile(dir=destination, suffix='.tar.gz', prefix='webmin-', delete=False) as stream:
        path = Path(stream.name)
        try:
            with tarfile.open(fileobj=stream, mode='w:gz') as archive:
                archive.add(source, arcname='webmin', filter=check)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            with tarfile.open(path, 'r:gz') as archive:
                if not archive.getmember('webmin/miniserv.conf').isfile():
                    raise ValueError('Incomplete configuration.')
                for item in archive:
                    if item.isfile():
                        with archive.extractfile(item) as data:
                            while data.read(65536):
                                pass
        except BaseException:
            stream.close()
            path.unlink(missing_ok=True)
            raise
    return path


def service(name, action):
    if not re.fullmatch('[a-zA-Z0-9_][a-zA-Z0-9_.@-]{0,119}',name):
        raise ValueError('Enter a simple service name.')
    if action not in ('status','start','stop','restart','reload','enable','disable'):
        raise ValueError('Unsupported operation.')
    if binary('systemctl') and Path('/run/systemd/system').is_dir():
        unit = name.removesuffix('.service')+'.service'
        if action=='status':
            return ['systemctl','show','--property=LoadState,ActiveState,UnitFileState',unit]
        return ['systemctl',action,unit]
    if name!='webmin' or action in ('enable','disable'):
        raise ValueError('Use Webmin Boot and Shutdown for this service manager.')
    if binary('webmin'):
        return ['webmin','server',action]
    return ['service','webmin',('one' if platform.system()=='FreeBSD' else '')+action]


def status(name):
    argv = service(name,'status')
    rc, lines = run(argv)
    if argv[0]=='systemctl':
        props = dict(line.split('=',1) for line in lines if '=' in line)
        if rc or props.get('LoadState')!='loaded':
            raise ValueError('Service not loaded. Check installation and unit name.')
        return props['ActiveState']+' / '+props.get('UnitFileState','unknown')
    return 'active' if rc==0 else 'unknown'


def verified(action, state):
    if action in ('enable','disable'):
        return state.endswith(' / '+action+'d')
    return state.split(' / ')[0]==('inactive' if action=='stop' else 'active')


def change(app, name, action, before):
    argv = service(name, action)
    host = socket.gethostname()
    print(host, '|', before, '|', ' '.join(argv))
    print('Runs as root (sudo -n if needed). May interrupt access, workloads or boot. No direct fee.')
    print('Keep console access and a tested backup. Restore prior settings and service state if needed.')
    if app.data.get('pending'):
        raise ValueError('Review the pending change first.')
    phrase = action.upper()+' '+name
    if app.ask('Type '+phrase+' to confirm backup, recovery access and change')!=phrase:
        return
    if status(name)!=before:
        raise ValueError('State changed. Review again.')
    app.remember('pending',[host,name,action,before])
    with busy('Applying and checking service state'):
        rc, _ = run(argv, change=True)
        after = status(name)
    ok = rc==0 and verified(action, after)
    app.event('service_verified' if ok else 'service_unverified')
    if ok:
        app.remember('pending',None)
    return after, ok
