# SPDX-License-Identifier: GPL-3.0-only
"""Administration actions in the existing Linux server menu."""
import http.client
import os
from pathlib import Path
import socket
import ssl
import subprocess
import tarfile
import webbrowser

from runtime import ui
from skill_progress import busy
import unix_inventory as inventory
import unix_services as services
import webmin_modules as modules


def show(title, lines):
    if ui.VT:
        with ui.screen():
            ui.reader(title, lines, ui.key)
    else:
        print(title, *lines, sep='\n')


def choose(app, title, rows):
    term, page = '', 0
    while True:
        matches = [r for r in rows if term in ' '.join(r).casefold()]
        items = dict(zip('ACDEFGHIJK',matches[page:page+10]))
        options = [(key,'>',' | '.join(row)) for key,row in items.items()]
        if page:
            options.append(('P','<','Previous'))
        if page+10<len(matches):
            options.append(('N','>','Next'))
        options.extend([('S','?','Search / blank resets'),('B','<','Back')])
        key = app.menu(f'{title} | {len(matches)} matches | page {page//10+1}',options)
        if key in items:
            return items[key]
        if key=='B':
            return
        if key=='S':
            term, page = app.ask('Filter').casefold(), 0
        else:
            page += 10 if key=='N' else -10


def connect(app, code='', test=False):
    port = inventory.discover()[2]
    base = modules.endpoint(app.ask('Verified Webmin HTTPS address', default='https://localhost:'+port))
    url = modules.module_url(base,code)
    print('Verify the intended Webmin host and module:',url)
    if app.ask('Check HTTPS from '+socket.gethostname()+'? [y/N]').lower()!='y':
        return
    try:
        with busy('Checking HTTPS'):
            result = modules.probe(base)
    except ssl.SSLError:
        show('TLS failed',['Check the server name, issuer and trusted CA on this client.'])
        app.event('webmin_tls_failed')
        return
    except (OSError,http.client.HTTPException):
        show('Connection failed',['Check DNS, listener, proxy prefix and permitted network access.'])
        app.event('webmin_connection_failed')
        return
    app.event('webmin_https_response')
    print('Dashboard HTTP',result,'| TLS verified. Sign-in and module permission still required.')
    if test or result>=500 or result==404 or os.getenv('SKILL_REMOTE_STAGE'):
        show('Webmin endpoint',[url,'Dashboard HTTP '+str(result),'Use the externally reachable host on your workstation.'])
        return
    print('Sign in in the browser. Review target, backups and recovery before applying changes.')
    if app.ask('Open in your browser? [y/N]').lower()=='y':
        if not webbrowser.open(url,new=2):
            show('Open manually',[url])


def catalog(app):
    key = app.menu('Webmin modules',[
        ('I','?','Discover installed modules on selected Unix host'),
        ('S','>','Common shortcuts | availability depends on host'),
        ('M','>','Enter another module ID'),('B','<','Back')])
    if key=='B':
        return
    if key=='M':
        code = app.ask('Module directory name')
        if code:
            connect(app,code)
        return
    if key=='I':
        root = Path(app.ask('Absolute Webmin installation directory',default=str(inventory.discover()[1])))
        rows = modules.installed(root)
        if not rows:
            show('No readable modules',['Check the installation path and account or use S for shortcuts.'])
            return
    else:
        rows = modules.shortcuts()
    while True:
        selected = choose(app,'Installed metadata' if key=='I' else 'Suggested shortcuts',rows)
        if not selected:
            return
        connect(app,selected[2])


def diagnostics(app):
    while True:
        row = choose(app,'Unix inventory',[(name,) for name in inventory.REPORTS]+[('Users and groups',)])
        if not row:
            return
        name = row[0]
        if name=='Users and groups':
            if os.name!='posix':
                raise ValueError('Select a Unix host.')
            import pwd
            lines = [f'{u.pw_name} | uid {u.pw_uid} | groups '+','.join(map(str,os.getgrouplist(u.pw_name,u.pw_gid)))
                     for u in pwd.getpwall() if u.pw_name.isprintable()]
        else:
            with busy('Reading '+name):
                rc, lines = inventory.run(inventory.REPORTS[name])
            if rc:
                show(name,['Command failed. Check platform support and permissions.'])
                app.event('inventory_failed')
                continue
        show(name,lines or ['No results'])
        app.event('inventory_checked')


def service(app):
    pending = app.data.get('pending')
    if pending:
        host,name,action,before = pending
        if host!=socket.gethostname():
            raise ValueError('Return to the original host to reconcile.')
        now = services.status(name)
        print(host,name,action,'| before',before,'| now',now)
        if app.ask('Type REVIEWED after checking service health and recovery to clear without retry')=='REVIEWED':
            app.remember('pending',None)
            app.event('service_reviewed')
        return
    name = app.ask('Service name',default='webmin')
    before = services.status(name)
    actions = [('A','+','start'),('S','-','stop'),('R','>','restart'),('L','>','reload')]
    if services.service(name,'status')[0]=='systemctl':
        actions.extend([('E','+','enable'),('D','-','disable')])
    key = app.menu(socket.gethostname()+' | '+name+' | '+before,actions+[('B','<','Back')])
    if key!='B':
        result = services.change(app,name,dict((k,v) for k,_,v in actions)[key],before)
        if result:
            state,ok = result
            show(name,[state,'State verified. Check application health separately.' if ok else
                       'Unverified. Check privileges and service logs. Return to S to reconcile.'])


def backup(app):
    source = inventory.discover()[0]
    dest = Path(app.ask('Absolute private backup directory',default=str(Path.home()/'webmin-backups')))
    print(socket.gethostname(),source,'to',dest,'| Sensitive unencrypted configuration only. Allow disk space.')
    if app.ask('Type BACKUP to create a private archive outside source control')=='BACKUP':
        with busy('Backing up configuration'):
            path = services.backup(source,dest)
        app.event('configuration_archived')
        show('Configuration archive read back',[str(path),'Check recovery on an isolated host before making changes.'])


def reviewed(fn):
    def perform(app):
        try:
            return fn(app)
        except ValueError as exc:
            app.event('failed')
            show('Administration stopped',[str(exc)])
        except (OSError, KeyError, subprocess.SubprocessError, tarfile.TarError):
            app.event('failed')
            show('Administration stopped',['Check permissions and tool availability. Check S for pending changes before retrying.'])
    return perform


ACTIONS = {
    'W': ('Webmin dashboard | HTTPS',connect),
    'M': ('Webmin modules | installed, shortcuts and custom',catalog),
    'H': ('Host and Webmin prerequisites',lambda app: inventory.host()),
    'T': ('Test Webmin HTTPS',lambda app: connect(app,test=True)),
    'U': ('Unix inventory | users, processes, storage, network, packages and timers',diagnostics),
    'S': ('Service state, lifecycle and startup | review pending changes',service),
    'K': ('Back up Webmin configuration',backup),
}

ACTIONS = {key: (label, reviewed(fn)) for key, (label, fn) in ACTIONS.items()}
