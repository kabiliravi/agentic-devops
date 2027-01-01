# SPDX-License-Identifier: GPL-3.0-only
"""Single-endpoint MongoDB connection diagnosis. No login or stored secrets."""
import socket
import ssl

from db_core import loopback,profile
from skill_progress import busy


def certificate_hint(exc):
    code = exc.verify_code
    if code in (62,64):
        return 'Name mismatch. Use the DNS name on the certificate or issue one covering this endpoint. A localhost certificate cannot verify a remote name.'
    if code in (9,10):
        return 'Certificate expired or not yet valid. Check the clock and certificate dates.'
    if code in (2,18,19,20,21,27):
        return 'Untrusted issuer or missing chain. Ask for the public issuing CA PEM, then rerun T with its absolute path. Verify the server sends intermediates.'
    return 'Certificate verification failed. Check the server chain, trusted CA and hostname.'


def ping(host,port,tls,ca):
    from pymongo import MongoClient
    opts = dict(host=host,tls=tls,serverSelectionTimeoutMS=5000,connectTimeoutMS=5000,socketTimeoutMS=5000)
    if not host.startswith('mongodb+srv://'):
        opts.update(port=port,directConnection=True)
    if ca:
        opts['tlsCAFile'] = ca
    with busy('Checking MongoDB ping'), MongoClient(**opts) as client:
        client.admin.command('ping')


def diagnose(host,port,tls=True,ca='',*,allow_plain=None):
    config = profile('mongodb',host,port,'diagnostic','admin',tls)
    if ca:
        from pathlib import Path
        if not Path(ca).is_absolute():
            return ['CA file failed. Use an absolute path to a public CA PEM.']
    port = config['port']
    srv = host.startswith('mongodb+srv://')
    lines = ['Client '+socket.gethostname()+' -> '+host+('' if srv else ':'+str(port)),
             'No account or password sent by this check. No settings changed.']
    remote,service = host,port
    if srv:
        try:
            from pymongo.uri_parser import parse_uri
            with busy('Resolving MongoDB SRV records'):
                seeds = parse_uri(host,connect_timeout=5)['nodelist']
                remote,service = seeds[0]
            lines.append(f'SRV OK | Testing one of {len(seeds)} targets: {remote}:{service}')
        except Exception:
            return lines+['SRV failed. Verify the cluster DNS name, DNS resolver, PyMongo and dnspython.']
    try:
        with busy('Resolving database hostname'):
            results = socket.getaddrinfo(remote,service,type=socket.SOCK_STREAM)
        lines.append('DNS OK | '+', '.join(dict.fromkeys(r[4][0] for r in results)))
    except OSError:
        return lines+['DNS failed. Check the hostname and client DNS or VPN.']
    if tls:
        try:
            context = ssl.create_default_context(cafile=ca or None)
        except (ValueError,OSError):
            return lines+['CA file failed. Choose a readable public CA certificate bundle in PEM format.']
    try:
        with busy('Connecting to database port'):
            sock = socket.create_connection((remote,service),timeout=5)
    except ConnectionRefusedError:
        return lines+['TCP refused. Check the port, running service, listener and forwarding.']
    except TimeoutError:
        return lines+['TCP timeout. Check routing, firewall, provider allowlist and forwarded port.']
    except OSError:
        return lines+['TCP failed. Check the client network, DNS addresses and port.']
    with sock:
        lines.append('TCP OK | Connected to '+sock.getpeername()[0]+':'+str(service))
        if tls:
            try:
                with busy('Verifying TLS certificate'),context.wrap_socket(sock,server_hostname=remote) as secure:
                    lines.append('TLS OK | '+secure.version()+' | Chain and hostname verified | Expires '+str(secure.getpeercert().get('notAfter','unknown')))
            except ssl.SSLCertVerificationError as exc:
                return lines+[f'TLS certificate error {exc.verify_code} | '+certificate_hint(exc)]
            except OSError as exc:
                reason = getattr(exc,'reason',None) or type(exc).__name__
                if 'CERTIFICATE_REQUIRED' in reason:
                    return lines+['TLS failed. The server requires a client certificate. A CA alone is insufficient.']
                lines += ['TLS failed | '+reason,
                          'TCP opened but TLS did not complete. Check net.tls.mode, client certificate requirements, port and proxy.']
                if not srv and not loopback(host) and allow_plain and allow_plain():
                    try:
                        ping(host,port,False,'')
                    except Exception:
                        lines.append('Plain ping inconclusive. Check mongod logs and that this port serves MongoDB.')
                    else:
                        lines.append('Plain MongoDB ping passed. This endpoint accepts unencrypted traffic. Configure server TLS with a certificate covering this DNS name before remote login.')
                return lines
        else:
            lines.append('TLS skipped for local loopback.')
    try:
        ping(host,port,tls,ca)
    except ImportError:
        return lines+['PyMongo missing. D checks the driver.']
    except Exception as exc:
        if getattr(exc,'code',None)==13:
            return lines+['MongoDB answered but denied anonymous ping. Check permissions using a database account.']
        return lines+['MongoDB ping failed ('+type(exc).__name__+'). Check server logs, client certificate requirements and driver compatibility.']
    return lines+['MongoDB ping OK. Credentials and permissions were not tested. If normal login fails, check authSource and replica set member DNS.']


def check(app,host,port,tls,ca,manual=False):
    from db_client import notice,receipt
    def consent():
        print('TLS negotiation failed. A plain ping sends driver metadata without encryption. No credentials are sent.')
        return app.ask('Test a password-free plain MongoDB ping once? [y/N]').lower()=='y'
    lines = diagnose(host,port,tls,ca,allow_plain=consent if manual else None)
    passed = lines[-1].startswith('MongoDB ping OK')
    receipt(app,'mongodb-connection-check',passed)
    if not manual:
        lines.insert(0,'Login failed. These are separate password-free checks. T tests again with another CA or endpoint.')
    notice('MongoDB connection diagnostics','\n'.join(lines))


def run(app):
    from db_client import drivers,local_tls
    old = app.data.get('database_endpoint') or app.data.get('database_profile',{})
    host = app.ask('MongoDB hostname or mongodb+srv:// DNS name',default=old.get('host','127.0.0.1'))
    port = 27017 if host.startswith('mongodb+srv://') else app.ask('TCP port',default=str(old.get('port',27017)))
    profile('mongodb',host,port,'diagnostic','admin',True)
    if not drivers(app,'mongodb',True,connecting=True):
        return
    local = local_tls('mongodb',host,int(port))
    tls = bool(local) or not loopback(host) or app.ask('Verify loopback TLS? [y/N]').lower()=='y'
    ca = app.ask('Public CA PEM absolute path (blank uses system trust)',default=local.get('tlsCAFile','')).strip('"') if tls else ''
    check(app,host,int(port),tls,ca,manual=True)
