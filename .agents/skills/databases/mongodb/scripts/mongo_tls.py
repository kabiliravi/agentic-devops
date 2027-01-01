# SPDX-License-Identifier: GPL-3.0-only
"""Verified loopback TLS for standalone Linux MongoDB."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import db_listener

CONF = Path('/etc/mongod.conf')

from db_tools import before_change


def managed(host,port):
    if not sys.platform.startswith('linux') or host not in ('127.0.0.1','localhost') or not CONF.is_file():
        return {}
    text = CONF.read_text('utf8')
    match = re.search(r'(?m)^ +CAFile: (/etc/mongod-loopback-[0-9]+/ca.pem)$',text)
    if match and db_listener.endpoint('mongodb',text)[1]==int(port):
        return dict(tls=True,tlsCAFile=match[1])
    return {}


def generate(directory,exe='/usr/bin/openssl'):
    def run(*args):
        subprocess.run([exe,*args],cwd=directory,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    (directory/'request.cnf').write_text('[req]\ndistinguished_name=dn\n[dn]\n')
    run('req','-config','request.cnf','-x509','-newkey','rsa:3072','-nodes','-sha256','-days','730',
        '-subj','/CN=MongoDB local CA','-addext','basicConstraints=critical,CA:TRUE',
        '-addext','keyUsage=critical,keyCertSign,cRLSign','-keyout','ca.key','-out','ca.pem')
    run('req','-config','request.cnf','-new','-newkey','rsa:3072','-nodes','-subj','/CN=localhost','-keyout','server.key','-out','server.csr')
    (directory/'extensions').write_text('basicConstraints=critical,CA:FALSE\nsubjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth,clientAuth\n')
    run('x509','-req','-in','server.csr','-CA','ca.pem','-CAkey','ca.key','-CAcreateserial',
        '-days','365','-sha256','-extfile','extensions','-out','server.crt')
    run('verify','-CAfile','ca.pem','-verify_ip','127.0.0.1','server.crt')
    (directory/'server.pem').write_bytes((directory/'server.key').read_bytes()+(directory/'server.crt').read_bytes())


def insertion(text,folder):
    hosts,port = db_listener.endpoint('mongodb',text)
    if hosts not in ('127.0.0.1','localhost') or re.search(r'(?m)^\s*(?:tls|ssl|replication|sharding)\s*:',text):
        raise ValueError('Requires a loopback-only standalone mongod without existing TLS settings.')
    _,line,indent = db_listener.settings('mongodb',text)
    block = ['tls:', '  mode: requireTLS','  certificateKeyFile: '+folder+'/server.pem',
             '  CAFile: '+folder+'/ca.pem','  allowConnectionsWithoutCertificates: true']
    return str(line)+'a\\'+r'\n'.join(indent+x for x in block),port


def setup(app):
    from db_client import drivers,notice,receipt
    if not sys.platform.startswith('linux') or not CONF.is_file() or CONF.resolve()!=CONF or CONF.stat().st_uid or CONF.stat().st_mode & 0o022:
        raise ValueError('Use the native Linux server with a protected /etc/mongod.conf.')
    text = CONF.read_text('utf8')
    stamp = str(time.time_ns())
    folder = '/etc/mongod-loopback-'+stamp
    suffix = '.before-tls-'+stamp
    edit,port = insertion(text,folder)
    if not Path('/usr/bin/openssl').is_file():
        raise ValueError('Install openssl on this server first.')
    if not db_listener.ensure_running(app,'mongodb') or not drivers(app,'mongodb',True,connecting=True):
        return
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError
    unit = 'mongod.service'
    user = subprocess.check_output(['/usr/bin/systemctl','show',unit,'-p','User','--value'],text=True).strip()
    if user not in ('mongodb','mongod'):
        raise ValueError('Expected a packaged MongoDB service account.')
    sudo = ['/usr/bin/sudo'] if os.geteuid() else []
    print('Require TLS on localhost and 127.0.0.1. Restart disconnects clients. Update all clients before reuse.')
    print('New server certificate valid 365 days. Public CA:',folder+'/ca.pem')
    print('The signing key is temporary. Plan certificate replacement before expiry. Backup:',str(CONF)+suffix)
    if not before_change(app):
        return
    if app.ask('Create certificates, require TLS and restart mongod? [y/N]').lower()!='y':
        return
    if not db_listener.verify('mongodb','127.0.0.1',port,sudo):
        raise ValueError('Expected mongod.service listening only on 127.0.0.1 at the configured port.')
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        generate(directory)
        if CONF.read_text('utf8')!=text:
            raise ValueError('Configuration changed. Review again.')
        subprocess.run(sudo+['/usr/bin/mkdir','-m','0755',folder],check=True)
        for name,owner,mode in [('server.pem',user,'0600'),('ca.pem','root','0644')]:
            subprocess.run(sudo+['/usr/bin/install','-o',owner,'-m',mode,str(directory/name),folder+'/'+name],check=True)
    try:
        subprocess.run(sudo+['/usr/bin/sed','-i'+suffix,'-e',edit,str(CONF)],check=True)
        subprocess.run(sudo+['/usr/bin/systemctl','restart',unit],check=True,timeout=120)
        with MongoClient('127.0.0.1',port,directConnection=True,tls=True,tlsCAFile=folder+'/ca.pem',
                         serverSelectionTimeoutMS=8000) as client:
            client.admin.command('ping')
    except (OSError,subprocess.SubprocessError,PyMongoError) as exc:
        raise ValueError('TLS verification incomplete. Inspect mongod.service and configuration. Backup if created: '+str(CONF)+suffix) from exc
    receipt(app,'mongodb-tls',True)
    notice('Verified TLS ping','Use B on this server. The browser automatically trusts '+folder+'/ca.pem')
