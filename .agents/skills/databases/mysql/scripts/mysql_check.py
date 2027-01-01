# SPDX-License-Identifier: GPL-3.0-only
"""Read the classic MySQL greeting without transmitting credentials."""
import socket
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


def probe(host,port):
    connected = False
    try:
        with socket.create_connection((host,port),timeout=5) as stream:
            connected = True
            header = receive(stream,4)
            size = int.from_bytes(header[:3],'little')
            if header[3] or not 1<=size<=8192:
                return 'protocol','Unexpected greeting. Check the classic MySQL port.'
            packet = receive(stream,size)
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
    if packet[0]==255 and len(packet)>=3:
        code = int.from_bytes(packet[1:3],'little')
        return 'rejected',f'Server rejected this client before login (MySQL {code}). Check host access and server logs.'
    offset = packet.find(b'\0',1)+14
    if packet[0]!=10 or offset<15 or len(packet)<offset+2:
        return 'protocol','Unexpected greeting. Verify this is classic MySQL.'
    if not int.from_bytes(packet[offset:offset+2],'little') & 0x0800:
        return 'plain','MySQL answered without advertising TLS. Use SSH and loopback or configure verified server TLS.'
    return 'tls','MySQL answered and advertised TLS. Certificate trust, hostname and login still need verification.'


def check(app,host,port):
    import db_client
    profile('mysql',host,port,'check','mysql',True)
    lines = [f'Client {socket.gethostname()} -> {host}:{port}']
    if loopback(host) and sys.platform.startswith('linux'):
        import db_listener
        lines.append('mysql.service: '+db_listener.status('mysql'))
    code,message = probe(host,int(port))
    ok = code=='tls' or (code=='plain' and loopback(host))
    db_client.receipt(app,'mysql-greeting-'+code,ok)
    lines.append(message)
    if not loopback(host):
        lines.append('For a VM-local database, choose S at Select target, then B with 127.0.0.1 on the server.')
    lines.append('No username or password sent by this test.')
    return '\n'.join(lines)


def run(app):
    import db_client
    old = app.data.get('database_endpoint',{})
    host = app.ask('MySQL hostname to test',default=old.get('host','127.0.0.1'))
    port = app.ask('Classic MySQL port',default=str(old.get('port',3306)))
    db_client.notice('MySQL connection check',check(app,host,port))
