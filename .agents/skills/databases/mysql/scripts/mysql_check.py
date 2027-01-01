# SPDX-License-Identifier: GPL-3.0-only
"""Read the classic MySQL greeting without transmitting credentials."""
import socket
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


def handshake(stream,host,ca):
    try:
        context = ssl.create_default_context(cafile=ca or None)
    except (OSError,ValueError):
        return 'ca-file','Cannot load the CA file. Select a readable PEM file from your server administrator.'
    # MySQL Protocol 4.1 SSLRequest ends before username and authentication data.
    request = struct.pack('<IIB23x',0x0200 | 0x0800,16777216,45)
    try:
        stream.sendall(bytes([len(request),0,0,1])+request)
        with context.wrap_socket(stream,server_hostname=host) as secure:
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


def probe(host,port,ca=None):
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
                return handshake(stream,host,ca)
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


def check(app,host,port,ca=None):
    import db_client
    profile('mysql',host,port,'check','mysql',True)
    lines = [f'Client {socket.gethostname()} -> {host}:{port}']
    if loopback(host) and sys.platform.startswith('linux'):
        import db_listener
        lines.append('mysql.service: '+db_listener.status('mysql'))
    code,message = probe(host,int(port),ca)
    ok = code in ('tls','verified') or (code=='plain' and loopback(host))
    db_client.receipt(app,'mysql-greeting-'+code,ok)
    lines.append(message)
    if not loopback(host) and code!='verified':
        lines.append('Use the provider database DNS endpoint, classic port and trusted CA bundle. Check the client IP allowlist.')
    elif code=='verified':
        lines.append('Use a provider-issued database account permitted from this client address.')
    lines.append('No username or password sent by this test.')
    return '\n'.join(lines)


def run(app):
    import db_client
    old = app.data.get('database_endpoint',{})
    host = app.ask('MySQL hostname to test',default=old.get('host','127.0.0.1'))
    port = app.ask('Classic MySQL port',default=str(old.get('port',3306)))
    ca = None
    if not loopback(host) or app.ask('Verify loopback TLS? [y/N]').lower()=='y':
        ca = app.ask('Trusted MySQL CA PEM path (blank uses system trust)')
    db_client.notice('MySQL connection check',check(app,host,port,ca))

def direct(app,host,port,user,ca):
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
            config = profile('mysql',host,port,user,'mysql',True,ca)
            print('Checking verified TLS for',host,port,'before login...',flush=True)
            code,detail = probe(host,int(port),ca)
        except (ValueError,OSError):
            code,detail = 'settings','Check the database hostname, port and absolute path to the trusted CA file.'
        db_client.receipt(app,'mysql-direct-'+code,code=='verified')
        if code=='verified':
            app.remember('database_endpoint',dict(host=host,port=int(port),ca=ca))
            print(detail)
            return config
        print(detail)
        choice = app.ask('C choose provider CA | H change endpoint | R retry | Enter cancel').upper()
        if choice=='C':
            ca = app.ask('Absolute CA PEM file or folder (blank for system trust)')
        elif choice=='H':
            host = app.ask('Provider database DNS name',default=host)
            port = app.ask('Classic MySQL port',default=str(port))
            ca = ''
        elif choice!='R':
            return None
