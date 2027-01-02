# SPDX-License-Identifier: GPL-3.0-only
"""Local Unix inventory, limited to fixed commands and public metadata."""
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
from webmin_modules import ROOTS, CONFIG, fields

PATH = '/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/sbin:/usr/local/bin'


def binary(name):
    if os.name != 'posix':
        return None
    if name == 'webmin':
        for root in ROOTS:
            candidate = root/'bin/webmin'
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    return shutil.which(name, path=PATH)


def run(argv, change=False):
    exe = binary(argv[0])
    if not exe:
        raise ValueError('Missing Unix command on this target: '+argv[0])
    cmd = [exe, *argv[1:]]
    if change and os.geteuid():
        sudo = binary('sudo')
        if not sudo:
            raise ValueError('Use an authorized administrator session.')
        cmd = [sudo, '-n', '--', *cmd]
    result = subprocess.run(cmd, timeout=180 if change else 20, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            env=dict(PATH=PATH, LC_ALL='C', SYSTEMD_PAGER='cat', PAGER='cat'))
    lines = result.stdout[:1000000].decode('utf8','replace').expandtabs().splitlines()
    clean = [''.join(c for c in line if c.isprintable())[:500] for line in lines[:10000]]
    if len(lines)>10000 or len(result.stdout)>1000000:
        clean.append('[Output truncated]')
    return result.returncode, clean


def discover():
    config = next((p for p in CONFIG if p.is_dir()), CONFIG[0])
    info = fields(config/'miniserv.conf')
    root = Path(info.get('root',''))
    if not root.is_absolute():
        root = next((p for p in ROOTS if p.is_dir()), ROOTS[0])
    port = info.get('port','')
    return config, root, port if re.fullmatch('[0-9]{1,5}',port) else '10000', info.get('ssl')


def host():
    config, root, port, tls = discover()
    lines = [platform.node(), platform.system()+' '+platform.release()+' '+platform.machine()]
    if os.name != 'posix':
        return lines+['Browser client only. Select SSH for Unix commands.']
    lines += ['Effective UID '+str(os.geteuid()), 'Configuration '+str(config),
              'Module root '+str(root), 'Port (default if unknown) '+port,
              'TLS setting '+{'1':'on','0':'off'}.get(tls,'unknown')]
    for name in ('webmin','systemctl','service','apt-get','dnf','pkg','sudo'):
        lines.append(name+' | '+(binary(name) or 'missing'))
    return lines


REPORTS = {
    'Uptime': ['uptime'],
    'Processes without arguments': ['ps','-eo','pid,user,pcpu,pmem,comm'],
    'Disk usage': ['df','-h'],
    'Memory': ['free','-h'] if binary('free') else ['vmstat'],
    'Storage devices': ['lsblk'] if binary('lsblk') else ['df','-i'],
    'Network interfaces': ['ip','-brief','address'] if binary('ip') else ['ifconfig','-a'],
    'Routes': ['ip','route'] if binary('ip') else ['netstat','-rn'],
    'Services': ['systemctl','list-units','--type=service','--no-pager'] if binary('systemctl') else ['service','-e'],
    'Timers': ['systemctl','list-timers','--no-pager'],
    'Packages': next(([name,*args] for name,args in [('dpkg-query',['-W']),('rpm',['-qa']),('pkg',['info']),('apk',['info'])] if binary(name)), ['pkg_info']),
    'Webmin commands': ['webmin','--list-commands','--describe'],
}
