# SPDX-License-Identifier: GPL-3.0-only
"""Linux package status and offline relocation for standalone mongod."""
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time

import db_listener as listener
from skill_progress import busy

UNIT = 'mongod.service'
CONF = Path('/etc/mongod.conf')


def locations(text):
    result = {}
    section = None
    for number,line in enumerate(text.splitlines(),1):
        code = line.partition('#')[0].rstrip()
        if not code:
            continue
        if not code[0].isspace():
            section = code
        match = re.fullmatch(r'( +)(dbPath|path):\s*(.+)',code)
        if not match or (section,match[2]) not in (('storage:','dbPath'),('systemLog:','path')):
            continue
        key = match[2]
        value = match[3].strip().strip('"\'')
        if key in result or not value.startswith('/'):
            raise ValueError('Expected one absolute dbPath and one absolute log path.')
        result[key] = (number,match[1],Path(value))
    if len(result)!=2:
        raise ValueError('Expected storage.dbPath and systemLog.path in /etc/mongod.conf.')
    return result


@busy('Checking MongoDB status')
def report():
    if not sys.platform.startswith('linux'):
        raise ValueError('Choose the Linux server target. H checks other platforms.')
    lines = [socket.gethostname()+' | '+UNIT]
    state = listener.status('mongodb')
    lines.append('Service state: '+state)
    proc = subprocess.run(['/usr/bin/systemctl','show',UNIT,'-p','LoadState,SubState,MainPID,Result,User'],
                          capture_output=True,text=True,timeout=8)
    lines.extend(proc.stdout.splitlines())
    try:
        text = CONF.read_text('utf8')
        host,port = listener.endpoint('mongodb',text)
        lines.append(f'Configured: {host} port {port}')
        tls = re.search(r'(?m)^ +(?:tls|ssl):[ \t]*\n(?: +[^\n]+\n)*? +mode:[ \t]*(requireTLS|preferTLS|allowTLS|disabled|requireSSL|preferSSL|allowSSL)\b',text)
        lines.append('TLS mode in config: '+(tls[1] if tls else 'not detected. Use T on the client to verify remote TLS.'))
    except (OSError,ValueError):
        lines.append('Configuration unavailable. Check /etc/mongod.conf and service installation.')
        return lines
    try:
        paths = locations(text)
        lines.extend(['Data: '+str(paths['dbPath'][2]),'Log: '+str(paths['path'][2])])
    except ValueError as exc:
        lines.append(str(exc))
    if shutil.which('ss'):
        sockets = subprocess.run(['ss','-H','-ltn','sport','=',str(port)],capture_output=True,text=True,timeout=5)
        lines.append(listener.socket_summary(sockets,port))
    else:
        lines.append('TCP listener check unavailable. Install iproute2.')
    if state!='active':
        lines.append('M > S for service controls. M > T can start a stopped loopback server and test access.')
        lines.append('If startup fails, review journalctl -u mongod.service -n 30 on this server.')
    else:
        address,_ = listener.auth_endpoint('mongodb')
        try:
            from db_client import drivers
            drivers(None,'mongodb')
            from mongo_tls import managed
            from pymongo import MongoClient
            with MongoClient(address,port,directConnection=True,serverSelectionTimeoutMS=3500,
                             socketTimeoutMS=3500,**managed(address,port)) as db:
                db.admin.command('ping')
            lines.append(f'Ping {address}:{port} passed. M > T tests anonymous database listing.')
        except ImportError:
            lines.append('Ping skipped. D installs PyMongo.')
        except Exception as exc:
            lines.append(f'Loopback ping unverified ({type(exc).__name__}). Check binding, port and TLS.')
    return lines


def status_screen(app):
    from db_client import key_frame,ui
    while True:
        lines = report()
        pos = 0
        with ui.screen():
            while True:
                height = max(1,ui.size()[1])
                start = pos//height*height
                key = key_frame('MongoDB server status',lines[start:start+height],
                                'P changes only the local port. L edits addresses and port.',
                                ['P Change port','L Listener','R Refresh','Q Back'],pos,len(lines))
                if key in ('Q','B','BACK','ESC','X'):
                    return
                if key in ('P','L','R'):
                    break
                pos = ui.move(key,pos,height,len(lines))
        if key!='R':
            listener.listener(app,'mongodb',port_only=key=='P')


def validate_path(path):
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+',str(path)) or '..' in path.parts or path.resolve()!=path:
        raise ValueError('Use absolute paths without links, spaces or parent traversal.')


def plan(text,data,log):
    paths = locations(text)
    old = paths['dbPath'][2]
    for path in (old,data,log):
        validate_path(path)
    if data==log or data in log.parents or old in log.parents or log in data.parents:
        raise ValueError('Keep the log file outside the database directory.')
    if data!=old and (old in data.parents or data in old.parents):
        raise ValueError('Choose a separate data directory.')
    args = []
    for key,new in [('dbPath',data),('path',log)]:
        number,indent,previous = paths[key]
        if new!=previous:
            args.extend(['-e',f'{number}c\\{indent}{key}: {new}'])
    return args


def offline():
    if listener.status('mongodb')!='inactive' or subprocess.run(
            ['/usr/bin/pgrep','-x','mongod'],stdout=subprocess.DEVNULL).returncode!=1:
        raise ValueError('Require a clean stop and no running mongod process. Use M > S to stop during maintenance.')


def relocate(app):
    from db_client import notice,receipt
    if not sys.platform.startswith('linux'):
        raise ValueError('Choose the native Linux server target.')
    if CONF.resolve()!=CONF or CONF.stat().st_uid or CONF.stat().st_mode & 0o022:
        raise ValueError('Expected a protected root-owned /etc/mongod.conf.')
    text = CONF.read_text('utf8')
    if re.search(r'(?m)^(replication|sharding):',text):
        raise ValueError('Only standalone MongoDB is supported.')
    paths = locations(text)
    old,previous = paths['dbPath'][2],paths['path'][2]
    print('Current data',old,'| Current log',previous)
    print('Use a new directory under a trusted, existing root-owned mount. Enter keeps each current path.')
    data = Path(app.ask('Data directory',default=str(old)))
    log = Path(app.ask('Log file in a new dedicated directory',default=str(previous)))
    args = plan(text,data,log)
    if not args:
        return
    user = subprocess.check_output(['/usr/bin/systemctl','show',UNIT,'-p','User','--value'],text=True).strip()
    if user not in ('mongodb','mongod'):
        raise ValueError('Expected the packaged mongodb or mongod service account.')
    sudo = ['/usr/bin/sudo'] if os.geteuid() else []
    as_user = ['/usr/bin/sudo','-u',user,'--'] if sudo else ['/usr/sbin/runuser','-u',user,'--']
    destinations = []
    if data!=old:
        destinations.append(data)
    if log!=previous and log.parent!=previous.parent:
        destinations.append(log.parent)
    if log!=previous and (log.exists() or log.is_symlink()):
        raise ValueError('Choose a new log filename.')
    for dest in destinations:
        if dest.exists() or dest.is_symlink() or not dest.parent.is_dir():
            raise ValueError('Choose new directories directly below an existing mount or parent.')
        for parent in dest.parents:
            if parent.stat().st_uid or parent.stat().st_mode & 0o022:
                raise ValueError('Destination parents must be root-owned and protected from other writers.')
    print('Need a backup? Cancel and use M > F while the original service is running, then stop it before relocation.')
    offline()
    suffix = '.before-storage-'+str(time.time_ns())
    backup = str(CONF)+suffix
    print('Offline copy',old,'->',data,'| Future log',log,'| Configuration backup',backup)
    print('Keep clients stopped. Verify a separate backup, free space, mount persistence and AppArmor/SELinux permissions.')
    if app.ask('Backup verified and ready to apply? [y/N]').lower()!='y':
        return
    def unchanged():
        offline()
        if CONF.read_text('utf8')!=text:
            raise ValueError('Configuration changed. Review again.')
    unchanged()
    if data!=old:
        if subprocess.run(as_user+['/usr/bin/test','-s',str(old/'WiredTiger')]).returncode:
            raise ValueError('Missing or empty WiredTiger metadata. Verify the source volume is mounted.')
        size = int(subprocess.check_output(as_user+['/usr/bin/du','-sb','--',str(old)]).split()[0])
        if shutil.disk_usage(data.parent).free<=size:
            raise ValueError('Insufficient free space on destination.')
    for dest in destinations:
        subprocess.run(sudo+['/usr/bin/mkdir','-m','0700','--',str(dest)],check=True)
        subprocess.run(sudo+['/usr/bin/chown',user,'--',str(dest)],check=True)
    if data!=old:
        subprocess.run(as_user+['/usr/bin/test','-d',str(old)],check=True)
        subprocess.run(as_user+['/usr/bin/cp','-a','--',str(old)+'/.',str(data)],check=True)
        subprocess.run(as_user+['/usr/bin/diff','-qr','--no-dereference','--',str(old),str(data)],
                       stdout=subprocess.DEVNULL,check=True)
    if log!=previous:
        subprocess.run(as_user+['/usr/bin/test','-w',str(log.parent)],check=True)
    unchanged()
    subprocess.run(sudo+['/usr/bin/sed','-i'+suffix,*args,str(CONF)],check=True)
    updated = locations(CONF.read_text('utf8'))
    if updated['dbPath'][2]!=data or updated['path'][2]!=log:
        raise ValueError('Check configuration before startup. Backup: '+backup)
    receipt(app,'mongodb-storage',True)
    notice('Paths updated | service remains stopped',
           'Start with M > S, then check S and verify data before allowing writes. Old files retained. Backup: '+backup)
