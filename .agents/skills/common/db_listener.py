# SPDX-License-Identifier: GPL-3.0-only
"""Native Linux database TCP listener review and changes."""
import ipaddress
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time

from db_core import PORTS

SERVICES = {'mongodb':'mongod.service','mysql':'mysql.service'}
CONFIGS = {'mongodb':('/etc/mongod.conf',),
           'mysql':('/etc/mysql/mysql.conf.d/mysqld.cnf','/etc/my.cnf','/etc/mysql/my.cnf')}

from db_tools import before_change


def config(engine):
    for filename in CONFIGS[engine]:
        path = Path(filename)
        if path.is_file() and path.resolve()==path:
            return path
    raise ValueError('No standard native configuration found. Check service installation and configuration path.')


def port_number(value):
    if not re.fullmatch('[0-9]{1,5}',str(value)) or not 1<=int(value)<=65535:
        raise ValueError('TCP port must be 1 through 65535.')
    return int(value)


def addresses(value):
    if value.strip()=='0.0.0.0':
        return '0.0.0.0'
    result = []
    for raw in value.split(','):
        try:
            addr = ipaddress.IPv4Address(raw.strip())
        except ValueError as exc:
            raise ValueError('Enter comma-separated IPv4 addresses assigned to this server.') from exc
        if addr.is_unspecified or addr.is_multicast or addr.is_reserved or addr.is_link_local:
            raise ValueError('Choose specific local IPv4 addresses, use 0.0.0.0 alone for all interfaces.')
        if str(addr) not in result:
            result.append(str(addr))
    return ','.join(result)


def settings(engine,text):
    mongo = engine=='mongodb'
    section = 'net' if mongo else 'mysqld'
    active = ''
    start = None
    found = {}
    indent = '  ' if mongo else ''
    for i,line in enumerate(text.splitlines(),1):
        code = line.split('#',1)[0].rstrip()
        if not code or code.startswith(';'):
            continue
        header = re.fullmatch(r'([\w-]+):',code) if mongo else re.fullmatch(r'\s*\[([^]]+)\]',code)
        if header:
            active = header[1]
            if active==section:
                if start:
                    raise ValueError('Multiple listener sections. Review manually.')
                start = i
            continue
        if mongo and not code[0].isspace():
            active = ''
        if active!=section:
            continue
        if mongo and re.match(r'\s*bindIpAll\s*:',code) or not mongo and re.match(r'\s*skip[-_]networking\b',code):
            raise ValueError('Resolve bindIpAll or skip-networking before changing the listener.')
        match = re.fullmatch(r'( +)(bindIp|port)\s*:\s*(.*)' if mongo else
                             r'(\s*)(bind[-_]address|port)\s*=\s*(.*)',code)
        if match:
            key = 'port' if match[2]=='port' else 'bind'
            if key in found:
                raise ValueError('Duplicate listener setting. Review manually.')
            if mongo:
                indent = match[1]
            found[key] = (i,match[3].strip().strip('"\''))
    if not start:
        raise ValueError('Missing standard '+section+' section. Review the active configuration.')
    return found,start,indent


def endpoint(engine,text):
    found,_,_ = settings(engine,text)
    host = found.get('bind',(0,'127.0.0.1' if engine=='mongodb' else '*'))[1]
    return host,port_number(found.get('port',(0,PORTS[engine]))[1])


def edits(engine,text,host,port,*,port_only=False):
    found,start,indent = settings(engine,text)
    host,port = addresses(host),port_number(port)
    mongo = engine=='mongodb'
    result = []
    for key,value in [('bind',('bindIp: ' if mongo else 'bind-address = ')+host),
                      ('port',('port: ' if mongo else 'port = ')+str(port))]:
        if port_only and key=='bind':
            continue
        number = found[key][0] if key in found else start
        result += ['-e',str(number)+('c' if key in found else 'a')+'\\'+indent+value]
    return result


def status(engine):
    try:
        proc = subprocess.run(['/usr/bin/systemctl','is-active',SERVICES[engine]],
                              capture_output=True,text=True,timeout=5)
        return proc.stdout.strip() or 'unknown'
    except (OSError,subprocess.TimeoutExpired):
        return 'unknown'


def auth_endpoint(engine):
    if not sys.platform.startswith('linux'):
        return '127.0.0.1',PORTS[engine]
    try:
        hosts,port = endpoint(engine,config(engine).read_text('utf8'))
    except (OSError,ValueError):
        print('Could not read native listener configuration. Checking default loopback endpoint.')
        hosts,port = '127.0.0.1',PORTS[engine]
    candidates = [s.strip() for s in hosts.split(',')]
    host = next((h for h in candidates if re.fullmatch(r'127(?:\.\d{1,3}){3}',h)),'127.0.0.1')
    host = str(ipaddress.IPv4Address(host))
    print('Checking',SERVICES[engine],host,port,flush=True)
    return host,port


def diagnostic(engine,host,port):
    unit = SERVICES[engine]
    return (f'Cannot reach {host}:{port} on {socket.gethostname()}. {unit} is {status(engine)}. '
            'M then L reviews the listener. M then S checks or starts the service. '
            f'On the server review journalctl -u {unit} -n 30 and ss -ltn.')


def verify(engine,host,port,sudo):
    unit = SERVICES[engine]
    pid = int(subprocess.check_output(['/usr/bin/systemctl','show',unit,'-p','MainPID','--value']))
    if pid<=0:
        return False
    output = subprocess.check_output(sudo+['/usr/bin/ss','-H','-ltnp','sport','=',str(port)],text=True)
    bound = {line.split()[3] for line in output.splitlines() if f'pid={pid},' in line}
    if host=='0.0.0.0':
        return bound=={'0.0.0.0:'+str(port)}
    return bound=={ip+':'+str(port) for ip in host.split(',')}


def socket_summary(result,port):
    if result.returncode or not isinstance(result.stdout,str):
        return 'TCP listener check unavailable'
    local = []
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields)>=5 and fields[0]=='LISTEN' and fields[3].endswith(':'+str(port)):
            address = fields[3]
            local.append(address+(' (all IPv4 interfaces)' if address.startswith('0.0.0.0:') else ''))
    return 'Local TCP: '+(', '.join(local) or 'no listener on configured port '+str(port))


def listener(app,engine,*,port_only=False):
    from db_client import notice,receipt
    if not sys.platform.startswith('linux'):
        raise ValueError('Listener editing requires a native Linux systemd server. Choose its SSH target.')
    unit = SERVICES[engine]
    path = config(engine)
    original = path.read_text('utf8')
    old,old_port = endpoint(engine,original)
    state = status(engine)
    print(socket.gethostname(),unit,state,path,'configured bind',old,'port',old_port)
    if Path('/usr/bin/ss').is_file():
        sockets = subprocess.run(['/usr/bin/ss','-H','-ltn','sport','=',str(old_port)],
                                 capture_output=True,text=True,timeout=5)
        print(socket_summary(sockets,old_port))
    else:
        raise ValueError('Install iproute2 to verify listening sockets before editing.')
    if state not in ('active','inactive','failed'):
        raise ValueError(diagnostic(engine,old,old_port))
    if path.stat().st_uid or path.stat().st_mode & 0o022:
        raise ValueError('Expected a protected root-owned configuration.')
    if not port_only and app.ask('Edit bind addresses and TCP port? [y/N]').lower()!='y':
        return
    while True:
        value = old if port_only else app.ask('Server IPv4 addresses, 0.0.0.0 for ALL interfaces, - cancels',
                        default='127.0.0.1' if old in ('localhost','*') else old)
        if value=='-':
            return
        try:
            host = addresses(value)
        except ValueError as exc:
            if port_only:
                raise
            print(exc)
            continue
        if host=='0.0.0.0':
            print('All IPv4 interfaces includes public interfaces. SSH browsing only needs loopback.')
        if (engine=='mongodb' and any(not ipaddress.ip_address(ip).is_loopback for ip in host.split(','))
                and not re.search(r'(?m)^security:\s*\n +authorization:\s*enabled\s*(?:#.*)?$',original)):
            print('Network binding needs MongoDB authorization first. Keep loopback during setup.')
            if app.ask('Open the authentication wizard now? [y/N]').lower()=='y':
                from db_access import secure
                secure(app,engine)
                print('Return to M then L to review the network listener after authentication.')
                return
            if port_only:
                return
            continue
        break
    while True:
        value = app.ask('Local TCP port 1-65535 | Enter keeps current | - cancels',default=str(old_port))
        if value=='-':
            return
        try:
            port = port_number(value)
            break
        except ValueError as exc:
            print(exc)
    if (host,port)==(old,old_port):
        print('No change.')
        return
    if any(not ipaddress.ip_address(ip).is_loopback for ip in host.split(',')):
        if engine=='mysql' and re.search(r'(?mi)^\s*skip[-_]grant[-_]tables\b',original):
            raise ValueError('Restore MySQL grant checking before enabling network access.')
        print('Network clients require verified TLS. Restrict the firewall to trusted clients. No firewall changes are made.')
        if app.ask('Authentication, TLS and firewall restrictions verified? [y/N]').lower()!='y':
            return
    for ip in host.split(','):
        with socket.socket() as sock:
            try:
                sock.bind((ip,port if port!=old_port or state!='active' else 0))
            except OSError as exc:
                raise ValueError(f'Cannot bind {ip}:{port}. Check interface assignment, permissions and port use.') from exc
    args = edits(engine,original,host,port,port_only=port_only)
    sudo = ['/usr/bin/sudo'] if os.geteuid() else []
    suffix = '.before-listener-'+str(time.time_ns())
    backup = str(path)+suffix
    if state!='active':
        print('Applying will start the currently stopped service.')
    print(f'{unit} {old}:{old_port} -> {host}:{port}. Restart disconnects clients. Backup {backup}')
    if engine=='mongodb' and not before_change(app):
        return
    if app.ask('Save configuration and restart? [y/N]').lower()!='y':
        return
    if path.resolve()!=path or path.read_text('utf8')!=original:
        raise ValueError('Configuration changed. Review again.')
    subprocess.run(sudo+['/usr/bin/sed','-i'+suffix,*args,str(path)],check=True)
    restart = sudo+['/usr/bin/systemctl','restart',unit]
    try:
        subprocess.run(restart,check=True,timeout=120)
        if not verify(engine,host,port,sudo):
            raise ValueError('Service socket mismatch.')
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        receipt(app,'listener-change',False)
        raise ValueError('Restart or listener verification failed. Review systemctl status '+unit+
                         '. Restore the previous configuration from '+backup+' to '+str(path)+' and restart after review.') from exc
    receipt(app,'listener-change',True)
    notice('Listener verified',f'{unit} is listening on {host}:{port}. Use K then E to update saved profiles.')


def ensure_running(app,engine):
    if not sys.platform.startswith('linux'):
        return True
    state = status(engine)
    if state not in ('inactive','failed'):
        return True
    unit = SERVICES[engine]
    hosts,port = endpoint(engine,config(engine).read_text('utf8'))
    print(socket.gethostname(),unit,state,'configured listener',hosts,port)
    if engine=='mongodb' and hosts not in ('localhost','127.0.0.1'):
        if not all(ip.is_loopback for ip in map(ipaddress.IPv4Address,hosts.split(','))):
            raise ValueError('Review M then L and restore loopback before starting for local authentication setup.')
    if app.ask('Start '+unit+' now and continue? [y/N]').lower()!='y':
        return False
    sudo = ['/usr/bin/sudo'] if os.geteuid() else []
    try:
        subprocess.run(sudo+['/usr/bin/systemctl','start',unit],check=True,timeout=120)
    except (subprocess.SubprocessError,OSError) as exc:
        raise ValueError('Start failed. Review systemctl status '+unit+' and journalctl -u '+unit+' -n 30.') from exc
    if status(engine)!='active':
        raise ValueError(diagnostic(engine,hosts,port))
    return True
