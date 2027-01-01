# SPDX-License-Identifier: GPL-3.0-only
"""Reviewed native tools for database setup, lifecycle and backup."""
from datetime import datetime,timezone
from pathlib import Path
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from skill_progress import busy
from db_core import PORTS, mysql_mode

DRIVERS = {'mariadb':'mariadb>=1.1.12,<2','mysql':'mysql-connector-python>=9.2,<10','mongodb':'pymongo>=4.8,<5'}
IMAGES = {'mysql':'mysql:8.4','mongodb':'mongo:8.0'}
SUFFIX = {'mysql':'.sql','mongodb':'.archive.gz'}


def path_for(value,folder=False):
    path = Path(value)
    if not path.is_absolute() or path.resolve()!=path or path.is_symlink() or not (
            path.is_dir() if folder else path.is_file() and path.stat().st_size>0):
        raise ValueError('Use an existing absolute path without links, on the selected target.')
    return path


def backup_directory(app,engine):
    default = str(Path.home()/(engine+'-backups'))
    while True:
        value = app.ask('Backup directory on this client (creates missing folders, - cancels)',default=default)
        if value=='-':
            return None
        try:
            path = Path(value or default).expanduser()
            if not path.is_absolute() or '..' in path.parts or path.resolve()!=path:
                raise ValueError('Choose an absolute path without links or parent traversal.')
            for folder in [*reversed(path.parents),path]:
                if folder.is_symlink():
                    raise ValueError('Choose a directory without symbolic links.')
                if not folder.exists():
                    folder.mkdir(mode=0o700)
                    protect(folder)
            root = path_for(str(path),folder=True)
            with tempfile.NamedTemporaryFile(dir=root,prefix='.backup-check-') as probe:
                probe.write(b'1')
                probe.flush()
            return root
        except (OSError,RuntimeError,ValueError,subprocess.CalledProcessError) as exc:
            print('Cannot use this backup directory.',exc,'Choose another directory or type - to cancel.')


def destination(root,engine,name,environment,now=None,host='localhost'):
    if not all(re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9_-]{0,63}',v) for v in (name,environment)):
        raise ValueError('Use letters, digits, underscores and hyphens for database and environment.')
    host = host.removeprefix('mongodb+srv://').replace(':','_')
    if not re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9._-]*',host):
        raise ValueError('Invalid backup host label.')
    when = now or datetime.now().astimezone()
    stamp = when.strftime('%Y%m%d%H%M%S')+'-'+str(int(when.timestamp()*1000))
    stem = name+'-'+environment+'-'+host+'-'+stamp
    if len(stem)>235:
        raise ValueError('Backup name too long. Use shorter database or environment labels.')
    if engine=='mysql':
        return root/(stem+'.sql')
    return root/stem/(name+SUFFIX[engine])


def protect(path):
    if os.name!='nt':
        path.chmod(0o700 if path.is_dir() else 0o600)
        return
    import csv
    system = Path(os.environ['SystemRoot'])/'System32'
    info = subprocess.check_output([str(system/'whoami.exe'),'/user','/fo','csv','/nh'])
    sid = next(csv.reader([info.decode('ascii','replace').strip()]))[-1]
    if not re.fullmatch(r'S-1-[0-9-]+',sid):
        raise ValueError('Cannot determine the current Windows account.')
    access = '(OI)(CI)F' if path.is_dir() else 'F'
    subprocess.run([str(system/'icacls.exe'),str(path),'/inheritance:r','/grant:r','*'+sid+':'+access],
                   capture_output=True,check=True)


def mongo_binary(tool):
    candidates = [shutil.which(tool)]
    if sys.platform=='win32':
        for key in ('ProgramW6432','ProgramFiles'):
            root = Path(os.environ.get(key,'C:/Program Files'))/'MongoDB'/'Tools'
            candidates.extend(sorted(root.glob('*/bin/'+tool+'.exe'),reverse=True))
    else:
        candidates.extend(Path(d)/tool for d in ('/usr/bin','/usr/local/bin','/opt/homebrew/bin'))
    for candidate in candidates:
        if not candidate or not Path(candidate).is_absolute() or not Path(candidate).is_file():
            continue
        try:
            probe = subprocess.run([str(candidate),'--version'],capture_output=True,timeout=10)
        except (OSError,subprocess.TimeoutExpired):
            continue
        version = re.search(rb'(?im)^'+tool.encode()+rb' version:\s*v?(\d+\.\d+\.\d+)',probe.stdout)
        if probe.returncode==0 and version and tuple(map(int,version[1].split(b'.'))) >= (100,3,0):
            print(tool,version[1].decode(),candidate)
            return str(candidate)
    return None


def install_tools(app):
    package = 'mongodb-database-tools'
    if sys.platform=='win32':
        args = ['winget','install','--exact','--id','MongoDB.DatabaseTools','--source','winget']
    elif sys.platform=='darwin':
        args = ['brew','install','mongodb/brew/'+package]
    elif sys.platform.startswith('linux'):
        prefix = ['/usr/bin/sudo','--'] if os.geteuid() else []
        if shutil.which('apt-get'):
            apt = '/usr/bin/apt-get'
            def preview():
                return subprocess.run([apt,'--simulate','--no-remove','install',package],
                                      capture_output=True,text=True)
            plan = preview()
            if plan.returncode:
                print('No install plan yet. Refresh configured package indexes and retry.')
                if not reviewed(app,prefix+[apt,'update'],'UPDATE'):
                    return False
                plan = preview()
            if plan.returncode:
                raise ValueError('APT cannot install mongodb-database-tools. Check the configured MongoDB repository. '
                                 'https://www.mongodb.com/docs/database-tools/installation/')
            print(plan.stdout)
            args = prefix+[apt,'--no-remove','install',package]
        elif shutil.which('dnf'):
            args = prefix+['/usr/bin/dnf','install',package]
        else:
            raise ValueError('Use MongoDB Database Tools from https://www.mongodb.com/docs/database-tools/installation/')
    else:
        raise ValueError('Unsupported package manager. See https://www.mongodb.com/docs/database-tools/installation/')
    return reviewed(app,args)


def ensure_tools(app,tool=None):
    required = (tool,) if tool else ('mongodump','mongorestore')
    paths = [mongo_binary(name) for name in required]
    if not all(paths):
        print(platform.node(),'needs MongoDB Database Tools 100.3+ for',
              ', '.join(n for n,p in zip(required,paths) if not p))
        print('Review the tools installation on this client. Cancel to stop the pending operation.')
        if not install_tools(app):
            return None
        paths = [mongo_binary(name) for name in required]
        if not all(paths):
            raise ValueError('Tools still unavailable after installation. Check PATH and retry M > G on this client.')
    return paths[0]


def backup_all(app,c=None,password=None):
    """One full native dump, published only after checking the inventory."""
    import db_core
    from db_client import drivers,notice,receipt
    if c is None:
        from db_listener import auth_endpoint
        from mongo_tls import managed
        host,port = auth_endpoint('mongodb')
        tls = managed(host,port)
        c = dict(engine='mongodb',host=host,port=port,user='',auth='admin',
                 tls=bool(tls),ca=tls.get('tlsCAFile',''))
        if not drivers(app,'mongodb',True,connecting=True):
            return False
    exe = ensure_tools(app,'mongodump')
    if not exe:
        return False
    print('Full logical dump including users and roles. Excludes local. Pause writes and protect the destination.')
    print('Source',c['host'],c['port'],'| Use an account with the backup role on admin.')
    if c.get('plain'):
        print('WARNING: This connection sends database contents without encryption.')
    print('For userAdminAnyDatabase alone, use U > Grant role on admin to assign backup to a dedicated account.')
    if password is None or app.ask('Use current login for backup? [Y/n]').lower()=='n':
        user = app.ask('Backup username (blank only for unauthenticated loopback)').strip()
        auth = app.ask('Authentication database',default='admin') if user else 'admin'
        c = dict(c,user=user,auth=auth)
        password = app.ask('Backup password',secret=True) if user else ''
    root = backup_directory(app,'mongodb')
    if root is None:
        return False
    env = app.ask('Environment (dev, qa, staging or prod)')
    now = datetime.now().astimezone()
    def folder(name):
        return destination(root,'mongodb',name,env,now,host=c['host']).parent.name
    target = root/folder('all-databases')
    print('Backup set',target)
    if app.ask('Type BACKUP to continue')!='BACKUP':
        return False
    session = db_core.connect(c,password)
    try:
        inventory = session.db.admin.command({'listDatabases':1,'nameOnly':True,'authorizedDatabases':False})
        expected = {d['name'] for d in inventory['databases']} - {'local'}
    finally:
        session.db.close()
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        protect(stage)
        dump = stage/'dump'
        args = [exe,'--gzip','--out='+str(dump)]
        if c['host'].startswith('mongodb+srv://'):
            args.append('--uri='+c['host'])
        else:
            args.extend(['--host='+c['host'],'--port='+str(c['port'])])
        if c['tls']:
            args.append('--ssl')
        if c.get('ca'):
            args.append('--sslCAFile='+c['ca'])
        if c['user']:
            config = stage/'login.yml'
            config.write_text(json.dumps({'password':password}),encoding='utf8')
            args.extend(['--config='+str(config),'--username='+c['user'],'--authenticationDatabase='+c['auth']])
        with busy('Backing up all MongoDB databases'):
            result = subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True)
        if result.returncode:
            raise ValueError('mongodump failed. Check backup privileges, available space and Database Tools version.')
        databases = [d for d in dump.iterdir() if d.is_dir()]
        if c['user'] and not (dump/'admin'/'system.users.bson.gz').is_file():
            raise ValueError('Missing account backup. Verify the backup role on admin. Change cancelled.')
        if not databases or expected.difference(d.name for d in databases):
            raise ValueError('Incomplete dump or empty database. Check inventory and backup privileges before continuing.')
        bundle = stage/'set'
        bundle.mkdir(mode=0o700)
        for db in databases:
            if not any(f.stat().st_size for f in db.glob('*.gz')):
                raise ValueError('Missing backup files. Change cancelled.')
            out = bundle/folder(db.name)
            out.mkdir(mode=0o700)
            db.rename(out/db.name)
        for extra in dump.iterdir():
            extra.rename(bundle/extra.name)
        if target.exists():
            raise ValueError('Backup already exists.')
        bundle.rename(target)
    receipt(app,'mongodb-backup-all',True)
    notice('Backup complete',str(target)+' | '+str(len(databases))+' database folders. Verify by restoring to an isolated server.')
    return True


def before_change(app,c=None):
    print('Back up all MongoDB databases before proceeding. A configuration copy alone cannot recover records.')
    choice = app.ask('B backup now | VERIFIED existing backup | SKIP without backup | Enter cancel').upper()
    if choice=='B':
        if not backup_all(app,c):
            return False
        return app.ask('Backup checked. Continue with the pending change? [y/N]').lower()=='y'
    return choice in ('VERIFIED','SKIP')


def transfer(app,c,password,name,restore):
    from db_client import notice,receipt
    engine = c['engine']
    sql = engine=='mysql'
    action = 'restore' if restore else 'backup'
    tool = ('mysql' if restore else 'mysqldump') if sql else ('mongorestore' if restore else 'mongodump')
    maria = c.get('server')=='mariadb'
    if maria:
        tool = 'mariadb' if restore else 'mariadb-dump'
    exe = shutil.which(tool) if sql else ensure_tools(app,tool)
    if not sql and not exe:
        return
    if not exe:
        raise ValueError('Install '+tool+' on the selected client host and verify PATH.')
    if restore:
        path = path_for(app.ask('Absolute path to trusted '+SUFFIX[engine]+' backup'))
        if not path.name.endswith(SUFFIX[engine]) or path.stat().st_nlink!=1:
            raise ValueError('Check the backup type. Linked files are refused.')
        destination(path.parent,engine,name,'check')
        if not sql and not (path.name.startswith(name+'-') or path.name==name+SUFFIX[engine]):
            raise ValueError('Choose an archive for this database.')
        print('Trusted backups only. Restore can execute SQL, overwrite data or partially apply. Back up first.')
    else:
        root = backup_directory(app,engine)
        if root is None:
            return
        path = destination(root,engine,name,app.ask('Environment (dev, qa, staging or prod)'),host=c['host'])
        if path.exists() or (not sql and path.parent.exists()):
            raise ValueError('Backup exists. Choose another name or wait one second.')
    print(tool,c['host'],c['port'],name,path)
    print('This uses a temporary, access-restricted password file on this client. Protect backups and temporary storage.')
    if app.ask('Type '+action.upper()+' to proceed',suggest=action.upper())!=action.upper():
        return
    if restore and not sql and not recovery_archive(app,c,password,name):
        return
    # The native clients require an option file. Restrict its directory before writing.
    with tempfile.TemporaryDirectory(prefix='db-client-') as tmp:
        private = Path(tmp)
        protect(private)
        config = private/'options'
        if sql:
            config.write_text('[client]\npassword='+json.dumps(password,ensure_ascii=False)+'\n',encoding='utf8')
            args = [exe,'--defaults-file='+str(config),'--protocol=TCP','--host='+c['host'],
                    '--port='+str(c['port']),'--user='+c['user']]
            if not maria:
                args.append('--ssl-mode='+mysql_mode(c))
            else:
                args += (['--ssl','--ssl-verify-server-cert' if mysql_mode(c)=='VERIFY_IDENTITY' else '--skip-ssl-verify-server-cert']
                         if c['tls'] else ['--skip-ssl'])
            if c['ca']:
                args.append('--ssl-ca='+c['ca'])
            args += (['--binary-mode','--local-infile=0','--one-database'] if restore else
                     ['--single-transaction','--routines','--events','--triggers','--hex-blob','--no-tablespaces'])
            if not maria and not restore:
                args.append('--set-gtid-purged=OFF')
            args.append(name)
        else:
            config.write_text(json.dumps({'password':password}),encoding='utf8')
            args = [exe,'--config='+str(config),'--host='+c['host'],'--port='+str(c['port']),
                    '--username='+c['user'],'--authenticationDatabase='+c['auth'],'--archive','--gzip']
            if not c['user']:
                args = [exe,args[2],args[3],'--archive','--gzip']
            if c['host'].startswith('mongodb+srv://'):
                args[2:4] = ['--uri='+c['host']]
            if c['tls']:
                args.append('--ssl')
            if c['ca']:
                args.append('--sslCAFile='+c['ca'])
            args += ['--stopOnError','--nsInclude='+name+'.*'] if restore else ['--db='+name]
        if restore:
            with path.open('rb') as source:
                with busy('Restoring database' if restore else 'Backing up database'):
                    subprocess.run(args,stdin=source,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
        else:
            if not sql:
                path.parent.mkdir(mode=0o700)
                protect(path.parent)
            with tempfile.TemporaryDirectory(dir=path.parent) as stage:
                temp = Path(stage)/'dump'
                protect(Path(stage))
                with temp.open('xb') as out:
                    with busy('Restoring database' if restore else 'Backing up database'):
                        subprocess.run(args,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.DEVNULL,check=True)
                if not temp.stat().st_size:
                    raise ValueError('Tool produced no backup.')
                protect(temp)
                os.link(temp,path)
    receipt(app,action,True)
    notice(action.title()+' completed',str(path)+'\nVerify the restored records and indexes in a separate test environment.')
    return path


def recovery_archive(app,c,password,name):
    import gzip
    print('Pause writers. A backup of',name,'is required before restore. Choose a private writable directory.')
    path = transfer(app,c,password,name,False)
    if not path:
        return None
    with busy('Checking recovery archive'),gzip.open(path,'rb') as stream:
        if not stream.read(1):
            raise ValueError('Recovery archive is empty. Restore cancelled.')
        while stream.read(1024*1024):
            pass
    print('Recovery archive checked:',path)
    return path


def reviewed(app,args,verb='INSTALL',data=None):
    from db_client import receipt
    if not shutil.which(args[0]):
        raise ValueError('Missing executable on selected target: '+args[0])
    print(platform.node(),subprocess.list2cmdline(args))
    if data:
        print(data)
    if app.ask('Type '+verb+' to proceed',suggest=verb)!=verb:
        return False
    subprocess.run(args,check=True,input=data,text=True)
    receipt(app,'database-'+verb.lower(),True)
    return True


def module_ready(executable,module):
    result = subprocess.run([str(executable),'-m',module,'--version'],
                            capture_output=True,timeout=30)
    return result.returncode==0


def installer(app,work):
    """Return a pip-capable interpreter with the same ABI as this client."""
    python = sys.executable
    if module_ready(python,'pip'):
        return python
    print('No working pip for',python,'on',platform.node())
    if module_ready(python,'ensurepip'):
        # Avoid changing a managed interpreter or installing into the system site.
        env = work/'installer'
        if not reviewed(app,[python,'-m','venv',str(env)]):
            return None
        python = str(env/('Scripts/python.exe' if os.name=='nt' else 'bin/python'))
    elif sys.platform.startswith('linux') and sys.prefix==sys.base_prefix:
        if shutil.which('apt-get'):
            args = ['apt-get','install','--no-remove','python3-pip']
        elif shutil.which('dnf'):
            args = ['dnf','install','python3-pip']
        elif shutil.which('zypper'):
            args = ['zypper','install','python3-pip']
        else:
            raise ValueError('Install the pip package matching '+python+' on this target and retry.')
        if os.geteuid()!=0:
            if not shutil.which('sudo'):
                raise ValueError('Ask the target administrator to install python3-pip for '+python+'.')
            args.insert(0,'sudo')
        print('This installs the system pip package and dependencies. Only the driver goes into your private folder.')
        try:
            if not reviewed(app,args):
                return None
        except subprocess.CalledProcessError as exc:
            raise ValueError('python3-pip installation failed. Check sudo rights, package sources and network on this host.') from exc
    else:
        raise ValueError('No pip or ensurepip for '+python+'. Repair this Python installation with pip enabled.')
    if not module_ready(python,'pip'):
        raise ValueError('pip still unavailable for '+python+'. Check that pip matches this Python version.')
    return python


def native(engine):
    mysql = engine=='mysql'
    if sys.platform=='win32':
        return ['winget','install','--exact','--id','Oracle.MySQL' if mysql else 'MongoDB.Server']
    if sys.platform=='darwin':
        return ['brew','install','mysql' if mysql else 'mongodb/brew/mongodb-community@8.0']
    if sys.platform.startswith('linux'):
        prefix = [] if os.geteuid()==0 else ['sudo']
        if shutil.which('apt-get'):
            return prefix+['apt-get','install','--no-remove','mysql-server' if mysql else 'mongodb-org']
        if shutil.which('dnf'):
            return prefix+['dnf','install','mysql-server' if mysql else 'mongodb-org']
        if shutil.which('zypper'):
            return prefix+['zypper','install','mysql-community-server' if mysql else 'mongodb-org']
    raise ValueError('No supported package manager. Use a Docker or Kubernetes target.')


def options(engine):
    if engine=='mysql':
        return 'MYSQL_ROOT_PASSWORD','/var/lib/mysql',[]
    return 'MONGO_INITDB_ROOT_PASSWORD','/data/db',[{'name':'MONGO_INITDB_ROOT_USERNAME','value':'root'}]


def resource(value):
    if not re.fullmatch('[a-z][a-z0-9-]{0,48}[a-z0-9]|[a-z]',value):
        raise ValueError('Use a short lowercase resource name with letters, digits and internal hyphens.')
    return value


def manifest(engine,name,namespace,secret):
    name,namespace,secret = map(resource,(name,namespace,secret))
    key,mount,env = options(engine)
    env.append({'name':key,'valueFrom':{'secretKeyRef':{'name':secret,'key':'password'}}})
    labels = {'app.kubernetes.io/instance':name}
    meta = dict(name=name,namespace=namespace)
    service = dict(apiVersion='v1',kind='Service',metadata=meta,
        spec=dict(clusterIP='None',selector=labels,ports=[dict(port=PORTS[engine])]))
    container = dict(name=engine,image=IMAGES[engine],env=env,
                     volumeMounts=[dict(name='data',mountPath=mount)])
    claim = dict(metadata=dict(name='data'),spec=dict(accessModes=['ReadWriteOnce'],
                 resources=dict(requests=dict(storage='10Gi'))))
    state = dict(apiVersion='apps/v1',kind='StatefulSet',metadata=meta,
        spec=dict(serviceName=name,replicas=1,selector=dict(matchLabels=labels),
                  template=dict(metadata=dict(labels=labels),spec=dict(automountServiceAccountToken=False,containers=[container])),
                  volumeClaimTemplates=[claim]))
    return json.dumps(dict(apiVersion='v1',kind='List',items=[service,state]),indent=2)


def setup(app,engine):
    from db_client import notice
    extra = [('G','+','Check or install MongoDB Database Tools'),('F','>','Back up all MongoDB databases'),('E','+','Enable verified TLS on MongoDB loopback'),
             ('T','?','Test and browse local MongoDB without credentials'),
             ('P','>','Storage | MongoDB data directory and log file')] if engine=='mongodb' else []
    action = app.menu(engine+' / Server setup',[
        ('L','>','Listener | inspect or change bind addresses and TCP port'),*extra,
        ('A','+','Authentication wizard | existing native server'),
        ('N','+','Native OS | selected machine or SSH VM'),('D','+','Docker | local port and named volume'),
        ('O','+','Podman | loopback and named volume'),('K','+','Kubernetes | single replica and persistent volume'),('S','>','Service status, start, stop or restart'),('B','<','Back')])
    if action=='B':
        return
    from db_access import secure
    if action=='G' and engine=='mongodb':
        if ensure_tools(app):
            notice('Database Tools ready','mongodump and mongorestore verified on '+platform.node())
        return
    if action=='F' and engine=='mongodb':
        return backup_all(app)
    if action=='E' and engine=='mongodb':
        from mongo_tls import setup as tls_setup
        return tls_setup(app)
    if action=='P' and engine=='mongodb':
        from mongo_storage import relocate
        return relocate(app)
    if action=='T' and engine=='mongodb':
        from db_access import test_anonymous
        return test_anonymous(app)
    if action=='L':
        from db_listener import listener
        return listener(app,engine)
    if action=='A':
        return secure(app,engine)
    def offer():
        if app.ask('Run authentication wizard on this native server? [y/N]').lower()=='y':
            secure(app,engine)
    if action=='N':
        if engine=='mongodb' and not before_change(app):
            return
        if engine=='mongodb' and (sys.platform=='win32' or sys.platform.startswith('linux') and
                platform.freedesktop_os_release().get('VERSION_ID')=='13' and platform.freedesktop_os_release().get('ID')=='debian'):
            from preflight import setup as mongo_setup
            mongo_setup(app)
            offer()
            return
        print('Development host only. Verify trusted vendor repositories, existing data, backups and service defaults first.')
        if reviewed(app,native(engine)):
            notice('Package command completed','Complete vendor initialization, restrict network access, then check service status and sign in.')
            offer()
    elif action=='S':
        service = 'mongod' if engine=='mongodb' else 'mysql'
        if sys.platform=='win32':
            service = 'MongoDB' if engine=='mongodb' else 'MySQL84'
        if sys.platform=='darwin':
            service = 'mongodb-community@8.0' if engine=='mongodb' else 'mysql'
        service = app.ask('Installed service name',default=service)
        if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9@_.-]*',service):
            raise ValueError('Invalid service name.')
        verb = app.ask('status, start, stop or restart',default='status')
        if verb not in ('status','start','stop','restart'):
            raise ValueError('Choose one of the listed operations.')
        if sys.platform=='win32':
            args = ['powershell.exe','-NoProfile','-Command',('Get' if verb=='status' else verb.title())+'-Service -Name '+service]
        elif sys.platform=='darwin':
            args = ['brew','services','info' if verb=='status' else verb,service]
        else:
            args = (['sudo'] if verb!='status' and os.geteuid() else [])+['systemctl','--no-pager',verb,service]
        if engine=='mongodb' and verb in ('stop','restart') and not before_change(app):
            return
        reviewed(app,args,verb.upper())
    elif action in ('D','O'):
        name = resource(app.ask('New container and volume prefix',default=engine+'-dev'))
        docker = ['podman']
        if action=='D':
            ctx = subprocess.check_output(['docker','context','show'],text=True).strip()
            docker = ['docker','--context',ctx]
        secret = path_for(app.ask('Absolute path to protected root password file on container host'))
        if ',' in str(secret) or not str(secret).isprintable() or (os.name!='nt' and secret.stat().st_mode & 0o077):
            raise ValueError('Use a private password file without commas in its path.')
        port = int(app.ask('Loopback host port',default=str(PORTS[engine])))
        if not 1<=port<=65535:
            raise ValueError('Invalid port.')
        key,mount,env = options(engine)
        if name+'-data' in subprocess.check_output(docker+['volume','ls','-q'],text=True).splitlines():
            raise ValueError('Volume exists. Select a fresh name to avoid reusing existing data.')
        args = docker+['run','-d','--name',name,'-p',f'127.0.0.1:{port}:{PORTS[engine]}',
                '-v',name+'-data:'+mount,'--mount','type=bind,src='+str(secret)+',dst=/run/secrets/db,readonly',
                '-e',key+'_FILE=/run/secrets/db']
        for entry in env:
            args.extend(['-e',entry['name']+'='+entry['value']])
        print('Check container host and disk capacity. Verify readiness using the browser.')
        if reviewed(app,args+[IMAGES[engine]],'CREATE'):
            subprocess.run(docker+['ps','--filter','name='+name],check=True)
    elif action=='K':
        ctx = subprocess.check_output(['kubectl','config','current-context'],text=True).strip()
        ns = resource(app.ask('Existing Kubernetes namespace'))
        name = resource(app.ask('New StatefulSet name',default=engine+'-dev'))
        secret = resource(app.ask('Existing Secret name with password key'))
        data = manifest(engine,name,ns,secret)
        kubectl = ['kubectl','--context',ctx,'-n',ns]
        print('Review cluster',ctx,ns,'| 10 GiB PVC may incur charges. Restrict cluster access before deployment.')
        if subprocess.check_output(kubectl+['get','pvc','data-'+name+'-0','--ignore-not-found','-o','name']).strip():
            raise ValueError('Existing persistent claim. Choose a fresh name.')
        if reviewed(app,kubectl+['create','--dry-run=server','-f','-'],'PREVIEW',data):
            if reviewed(app,kubectl+['create','-f','-'],'CREATE',data):
                subprocess.run(kubectl+['rollout','status','statefulset/'+name,'--timeout=180s'],check=True)
