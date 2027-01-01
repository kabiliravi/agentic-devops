# SPDX-License-Identifier: GPL-3.0-only
"""Read the classic MySQL greeting without transmitting credentials."""
import socket
from skill_progress import busy
import ssl
import struct
import sys
from db_core import loopback,profile


def receive(stream,n):
    data = bytearray()
    while len(data)<n:
        chunk = stream.recv(n-len(data))
        if not chunk:
            raise EOFError
        data.extend(chunk)
    return bytes(data)


def choose_mode(app,server='mysql'):
    print('V VERIFY_IDENTITY | Check CA and hostname (default)')
    if server!='mariadb':
        print('C VERIFY_CA       | Check certificate chain only')
    print('R REQUIRED        | Encrypted, no certificate or hostname verification')
    while True:
        choice = app.ask('SSL mode [V] | R | X cancel' if server=='mariadb' else 'SSL mode [V] | C | R | X cancel').strip().upper()
        if choice in ('','V','VERIFY_IDENTITY'):
            return 'VERIFY_IDENTITY'
        if choice=='X':
            return None
        if server=='mariadb' and choice in ('C','VERIFY_CA'):
            continue
        if choice in ('C','VERIFY_CA','R','REQUIRED'):
            print('Without hostname verification an impostor could intercept credentials and data.')
            if app.ask('Accept this risk for this profile? [y/N]').lower()=='y':
                return 'REQUIRED' if choice in ('R','REQUIRED') else 'VERIFY_CA'


def handshake(stream,host,ca,mode='VERIFY_IDENTITY'):
    try:
        if mode=='REQUIRED':
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
        else:
            context = ssl.create_default_context(cafile=ca or None)
            if mode=='VERIFY_CA':
                context.check_hostname = False
    except (OSError,ValueError):
        return 'ca-file','Cannot load the CA file. Select a readable PEM file from your server administrator.'
    # MySQL Protocol 4.1 SSLRequest ends before username and authentication data.
    request = struct.pack('<IIB23x',0x0200 | 0x0800,16777216,45)
    try:
        stream.sendall(bytes([len(request),0,0,1])+request)
        with context.wrap_socket(stream,server_hostname=host) as secure:
            if mode=='REQUIRED':
                return 'encrypted',f'{secure.version()} encrypted. Server identity unchecked.'
            if mode=='VERIFY_CA':
                return 'chain',f'{secure.version()} chain verified. Hostname unchecked.'
            return 'verified',f'{secure.version()} certificate chain and hostname verified. Login was not tested.'
    except ssl.SSLCertVerificationError as exc:
        if exc.verify_code in (62,64):
            return 'hostname','Server identity mismatch. Use the DNS name on the certificate or reissue it with the requested name in its SAN.'
        if exc.verify_code in (9,10):
            return 'validity','Certificate expired or not yet valid. Check the clock and certificate dates.'
        if exc.verify_code in (18,19,20,21):
            return 'issuer','Untrusted or incomplete chain. Use the issuing CA PEM from a trusted administrator, then retest the hostname.'
        return 'certificate',f'Certificate verification failed (code {exc.verify_code}). Review server certificate and CA chain.'
    except ssl.SSLError:
        return 'handshake','TLS negotiation failed. Check server TLS versions, ciphers and client certificate requirements.'
    except OSError:
        return 'interrupted','TCP opened but TLS negotiation was interrupted. Check server and proxy logs.'


@busy('Testing database connection')
def probe(host,port,ca=None,mode='VERIFY_IDENTITY'):
    connected = False
    try:
        with socket.create_connection((host,port),timeout=5) as stream:
            connected = True
            header = receive(stream,4)
            size = int.from_bytes(header[:3],'little')
            if header[3] or not 1<=size<=8192:
                return 'protocol','Unexpected greeting. Check the classic MySQL port.'
            packet = receive(stream,size)
            if packet[0]==255 and len(packet)>=3:
                code = int.from_bytes(packet[1:3],'little')
                return 'rejected',f'Server rejected this client before login (MySQL {code}). Check host access and server logs.'
            offset = packet.find(b'\0',1)+14
            if packet[0]!=10 or offset<15 or len(packet)<offset+2:
                return 'protocol','Unexpected greeting. Verify this is classic MySQL.'
            if not int.from_bytes(packet[offset:offset+2],'little') & 0x0800:
                return 'plain','MySQL answered without advertising TLS. Check the provider TLS endpoint and classic MySQL port.'
            if ca is not None:
                return handshake(stream,host,ca,mode)
            return 'tls','MySQL advertised TLS. Verification skipped for the local plaintext test.'
    except socket.gaierror:
        return 'dns','DNS resolution failed on this client.'
    except PermissionError:
        return 'blocked','Connection blocked by local policy or OS permissions.'
    except ConnectionRefusedError:
        return 'refused','Connection refused. Check the service and bind address.'
    except TimeoutError:
        return ('greeting-timeout','TCP opened but the greeting timed out.') if connected else ('timeout','TCP timed out. Check routing and firewall rules.')
    except (OSError,EOFError):
        return ('closed','TCP opened but the connection closed before a complete greeting.') if connected else ('network','TCP connection failed. Check network reachability.')


def check(app,host,port,ca=None,mode='VERIFY_IDENTITY'):
    import db_client
    profile('mysql',host,port,'check','mysql',True)
    lines = [f'Client {socket.gethostname()} -> {host}:{port}']
    if loopback(host) and sys.platform.startswith('linux'):
        import db_listener
        lines.append('mysql.service: '+db_listener.status('mysql'))
    code,message = probe(host,int(port),ca,mode)
    ok = code in ('tls','verified','chain','encrypted') or (code=='plain' and loopback(host))
    db_client.receipt(app,'mysql-greeting-'+code,ok)
    lines.append(message)
    if not loopback(host) and not ok:
        lines.append('Use the provider database DNS endpoint, classic port and trusted CA bundle. Check the client IP allowlist.')
    elif ok:
        lines.append('Use a provider-issued database account permitted from this client address.')
    lines.append('No username or password sent by this test.')
    return '\n'.join(lines)


def run(app):
    import db_client
    old = app.data.get('database_endpoint',{})
    host = app.ask('MySQL hostname to test',default=old.get('host','127.0.0.1'))
    port = app.ask('Classic MySQL port',default=str(old.get('port',3306)))
    mode = 'VERIFY_IDENTITY' if loopback(host) else choose_mode(app)
    if not mode:
        return
    ca = None
    if mode=='REQUIRED':
        ca = ''
    elif not loopback(host) or app.ask('Verify loopback TLS? [y/N]').lower()=='y':
        ca = app.ask('Trusted MySQL CA PEM path (blank uses system trust)')
    db_client.notice('MySQL connection check',check(app,host,port,ca,mode))

def direct(app,host,port,user,ca,mode='VERIFY_IDENTITY',server='mysql'):
    """Check a direct endpoint before requesting credentials. Never carry a password across hosts."""
    from pathlib import Path
    import db_client
    while True:
        ca = ca.strip().strip('"')
        if ca and Path(ca).is_absolute() and Path(ca).is_dir():
            folder = Path(ca)
            options = sorted(p.name for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ('.pem','.crt','.cer'))
            if options:
                _,selected = db_client.pick(app,'Choose trusted provider CA (PEM)',options)
                if not selected:
                    return None
                ca = str(folder/selected)
        try:
            if loopback(host):
                raise ValueError('Use the remote database DNS endpoint for this connection.')
            config = profile('mysql',host,port,user,'mysql',True,ca,mode)
            print('Checking TLS',mode,'for',host,port,'before login...',flush=True)
            code,detail = probe(host,int(port),ca,mode)
        except (ValueError,OSError):
            code,detail = 'settings','Check the database hostname, port and absolute path to the trusted CA file.'
        passed = code=={'VERIFY_IDENTITY':'verified','VERIFY_CA':'chain','REQUIRED':'encrypted'}[mode]
        db_client.receipt(app,'mysql-direct-'+code,passed)
        if passed:
            app.remember('database_endpoint',dict(host=host,port=int(port),ca=ca))
            print(detail)
            return config
        print(detail)
        choice = app.ask('M SSL mode | C choose provider CA | H change endpoint | R retry | Enter cancel').upper()
        if choice=='M':
            mode = choose_mode(app,server)
            if not mode:
                return None
            if mode=='REQUIRED':
                ca = ''
        elif choice=='C':
            if mode=='REQUIRED':
                mode = 'VERIFY_IDENTITY'
            ca = app.ask('Absolute CA PEM file or folder (blank for system trust)')
        elif choice=='H':
            mode = 'VERIFY_IDENTITY'
            host = app.ask('Provider database DNS name',default=host)
            port = app.ask('Classic MySQL port',default=str(port))
            ca = ''
        elif choice!='R':
            return None
