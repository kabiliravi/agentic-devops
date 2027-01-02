# SPDX-License-Identifier: GPL-3.0-only
"""Reviewed account and role changes on the selected database connection."""
from contextlib import closing
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
import db_core as core

ACTIONS = ['List accounts','List roles and memberships','Inspect grants','Create user','Set password',
           'Drop user','Create role','Drop role','Grant role','Revoke role','Grant privileges','Revoke privileges']

from db_tools import before_change


def password(app):
    value = app.ask('New password',secret=True)
    if not value or not value.isprintable() or value != app.ask('Confirm new password',secret=True):
        raise ValueError('Enter matching nonempty printable passwords.')
    return value


def field(app,label,default=''):
    value = app.ask(label,default=default)
    if not value or not value.isprintable():
        raise ValueError('A name is required.')
    return value


def restore_access(app,c,session):
    """Inspect the connected account and offer an additive, database-scoped role."""
    from db_client import notice,receipt,safe
    client = session.db
    info = client.admin.command('connectionStatus')['authInfo']
    if info['authenticatedUsers']!=[{'user':c['user'],'db':c['auth']}] or not c['user']:
        raise ValueError('Choose a connection authenticated as the intended restore user.')
    suggested = getattr(app,'restore_destination','')
    name = app.ask('Destination database name (- cancels)',default=suggested if isinstance(suggested,str) else '').strip()
    if not name or name=='-':
        return
    if not re.fullmatch('[a-zA-Z0-9_][a-zA-Z0-9_-]{0,62}',name) or name.lower() in ('admin','local','config'):
        raise ValueError('Choose an application database for the restore.')
    roles = {(r['role'],r['db']) for r in info['authenticatedUserRoles']}
    def inspect():
        try:
            with client[name].list_collections() as cursor:
                count = sum(1 for _ in cursor)
        except Exception as error:
            if getattr(error,'code',None)!=13:
                raise
            return 'listCollections denied (13).'
        return 'listCollections passed. Visible collections: '+str(count)
    status = inspect()
    summary = '\n'.join([f"{c['host']}:{c['port']} | {safe(c['user'])} in {safe(c['auth'])}",
                        'Destination: '+name,status,'Current roles:']+
                       [safe(role)+' on '+safe(db) for role,db in sorted(roles)])
    if ('readWrite',name) in roles or roles & {('root','admin'),('readWriteAnyDatabase','admin'),('dbOwner',name)}:
        notice('Restore access check',summary+'\nA data role already exists. Verify the endpoint and account if listing fails.')
        return
    notice('Restore access check',summary+'\nreadWrite allows inserting, changing and deleting application data. '
           'It does not grant dropDatabase. Use U > M to inspect custom roles.')
    if not roles & {('userAdminAnyDatabase','admin'),('userAdmin',name)}:
        notice('Review grants','Use an authorized administrator and M > Grant role for the restore account. No changes made.')
        return
    grant = {'role':'readWrite','db':name}
    print('Add readWrite on',name,'to',safe(c['user']),'in',safe(c['auth']),'at',c['host'],c['port'])
    if not c.get('tls') and not core.loopback(c['host']):
        print('Unencrypted remote connection. Use only on a trusted private network or VPN.')
    if app.ask('Type GRANT to review backup choices and add only this role')!='GRANT':
        return
    if not before_change(app,c):
        return
    owner = client[c['auth']]
    owner.command({'grantRolesToUser':c['user'],'roles':[grant]})
    receipt(app,'mongodb-restore-role-granted',True)
    print('Grant accepted. Checking saved role and collection access.')
    verified = owner.command({'usersInfo':c['user']})['users']
    if not any(grant in account['roles'] for account in verified):
        raise ValueError('Grant accepted but not verified. Inspect grants before retrying.')
    status = inspect()
    notice('Restore role verified','readWrite on '+name+'\n'+status+
           '\nReconnect before retrying the restore. To undo, choose M > Revoke role for the same user and database.')


def access_center(app,c,session):
    from db_client import my_access,problem
    while True:
        sql = c['engine']=='mysql'
        title = 'MariaDB' if c.get('server')=='mariadb' else 'MySQL' if sql else 'MongoDB'
        actions = [('A','>','Bulk grants | all roles or super administrator'),
                   ('C','?','Catalog | role descriptions and privileges'),
                   ('G','?','My grants and delegation rights'),
                   ('M','>','Manage users, roles, memberships and privileges'),
                   ('B','<','Back')]
        if not sql:
            actions[:0] = [('R','?','Check JSON restore access and optionally grant readWrite on one database'),
                           ('I','?','Check authenticated user and roles')]
        action = app.menu(title+' / Access management',actions)
        if action not in [r[0] for r in actions] or action=='B':
            return
        try:
            if action in ('C','G','A'):
                import db_grants
                try:
                    if action=='A':
                        db_grants.bulk(app,c,session)
                    elif action=='G':
                        db_grants.my_grants(app,c,session)
                    else:
                        db_grants.catalog(app,c,session,None if sql else c['auth'])
                except db_grants.Cancel:
                    pass
            elif action=='R':
                restore_access(app,c,session)
            elif action=='I':
                my_access(session)
            else:
                manage(app,c,session,None if sql else c['auth'])
        except Exception as exc:
            from db_client import failure,Jump
            if isinstance(exc,Jump):
                raise
            problem(app,'Access operation stopped',failure(exc)+' Inspect current grants before retrying.',c['engine']+'-access',exc)


def mongo_data_access(app,c,session):
    """Offer an additive grant only to the authenticated local user administrator."""
    from db_client import notice,receipt,safe
    if c['engine']!='mongodb' or not core.loopback(c['host']):
        raise ValueError('Run P on the MongoDB server with a loopback connection. I shows current roles.')
    admin = session.db.admin
    info = admin.command('connectionStatus')['authInfo']
    users = info['authenticatedUsers']
    roles = {(r['role'],r['db']) for r in info['authenticatedUserRoles']}
    if len(users)!=1 or users[0]['db']!='admin' or users[0]['user']!=c['user']:
        raise ValueError('Sign in as the intended user administrator with authentication database admin.')
    if roles & {('root','admin'),('readWriteAnyDatabase','admin')}:
        notice('Broad data access already assigned','Verify the Compass server, account and authentication database. Reconnect Compass and check I for roles.')
        return
    if ('userAdminAnyDatabase','admin') not in roles:
        raise ValueError('Ask an authorized user administrator to grant readWrite on the intended database using U.')
    print('Signed in as',safe(c['user']),'in admin on',c['host'],c['port'])
    print('User administration alone does not grant application data access.')
    choice = app.ask('D one database (recommended) | A read and write all application databases | Enter cancel').upper()
    if choice=='D':
        db = app.ask('Database to grant readWrite on (can be new)').strip()
        if not re.fullmatch('[a-zA-Z0-9_-]{1,63}',db) or db in ('admin','config','local'):
            raise ValueError('Choose an application database name.')
        role = 'readWrite'
    elif choice=='A':
        role,db = 'readWriteAnyDatabase','admin'
        print('This allows reading, changing and deleting data across existing and future application databases.')
    else:
        return
    if (role,db) in roles:
        notice('Already assigned','Reconnect Compass with this same account and authentication database admin.')
        return
    grant = dict(role=role,db=db)
    print('Add',role,'on',db,'to',safe(c['user']),'in admin. Existing roles stay assigned.')
    if app.ask('Grant this data access? [y/N]').lower()!='y':
        return
    if not before_change(app,c):
        return
    admin.command({'grantRolesToUser':c['user'],'roles':[grant]})
    receipt(app,'mongodb-data-grant',True)
    updated = admin.command({'usersInfo':c['user']})['users']
    if not any(r['role']==role and r['db']==db for account in updated for r in account['roles']):
        raise ValueError('Grant returned successfully but could not be verified. Inspect U before retrying.')
    notice('Data role verified',role+' on '+db+'. Reconnect Compass with authentication database admin. Create your first collection or refresh the database list.')


def mongo_plan(app,action,db):
    if action=='List accounts':
        return {'usersInfo':1}
    if action=='List roles and memberships':
        return {'rolesInfo':1,'showBuiltinRoles':True,'showPrivileges':True}
    role = action in ('Create role','Drop role','Grant privileges','Revoke privileges')
    if action in ('Grant role','Revoke role','Inspect grants'):
        role = app.ask('Target is a role? [y/N]').lower()=='y'
    target = field(app,'Target role' if role else 'Target username')
    if action=='Inspect grants':
        return {'rolesInfo' if role else 'usersInfo':target,'showPrivileges':True}
    if action=='Create user':
        return {'createUser':target,'roles':[]}
    if action=='Set password':
        return {'updateUser':target}
    if action=='Create role':
        return {'createRole':target,'roles':[],'privileges':[]}
    if action.startswith('Drop'):
        return {'dropRole' if role else 'dropUser':target}
    grant = action.startswith('Grant')
    if action.endswith('role'):
        key = ('grantRolesTo' if grant else 'revokeRolesFrom')+('Role' if role else 'User')
        return {key:target,'roles':[{'role':field(app,'Assigned role, e.g. read or readWrite'),
                                    'db':field(app,'Role database',db)}]}
    scope = field(app,'Resource DATABASE, COLLECTION, ALL databases or CLUSTER','DATABASE').upper()
    if scope=='CLUSTER':
        resource = {'cluster':True}
    elif scope in ('DATABASE','COLLECTION','ALL'):
        resource = {'db':'' if scope=='ALL' else field(app,'Resource database',db),
                    'collection':field(app,'Collection') if scope=='COLLECTION' else ''}
    else:
        raise ValueError('Unknown resource type.')
    actions = [s.strip() for s in field(app,'Comma-separated MongoDB actions, e.g. find,insert').split(',')]
    if not all(re.fullmatch('[a-zA-Z][a-zA-Z0-9]*',s) for s in actions):
        raise ValueError('Use action names only.')
    return {'grantPrivilegesToRole' if grant else 'revokePrivilegesFromRole':target,
            'privileges':[{'resource':resource,'actions':actions}]}


def account(app,label):
    name = field(app,label)
    host = field(app,'Account host | % means any host','localhost')
    if not re.fullmatch(r'[A-Za-z0-9_.@+-]+',name) or not re.fullmatch(r'[A-Za-z0-9.:%_-]+',host):
        raise ValueError('Unsupported account or host characters.')
    return "'"+name+"'@'"+host+"'"


def mysql_plan(app,action):
    if action=='List accounts':
        return 'SELECT User,Host,account_locked,plugin FROM mysql.user'
    if action=='List roles and memberships':
        return 'SELECT FROM_USER,FROM_HOST,TO_USER,TO_HOST,WITH_ADMIN_OPTION FROM mysql.role_edges'
    target = account(app,'Target account or role name')
    simple = {'Inspect grants':'SHOW GRANTS FOR ','Create user':'CREATE USER ','Set password':'ALTER USER ',
              'Drop user':'DROP USER ','Create role':'CREATE ROLE ','Drop role':'DROP ROLE ',
              'Lock user':'ALTER USER ','Unlock user':'ALTER USER '}
    if action in simple:
        suffix = {'Lock user':' ACCOUNT LOCK','Unlock user':' ACCOUNT UNLOCK'}.get(action,'')
        return simple[action]+target+suffix
    if action=='Rename account or role':
        return 'RENAME USER '+target+' TO '+account(app,'New account or role')
    grant = action.startswith('Grant')
    if action=='Set default roles':
        mode = field(app,'ALL, NONE or ONE','ALL').upper()
        if mode not in ('ALL','NONE','ONE'):
            raise ValueError('Invalid role mode.')
        return 'SET DEFAULT ROLE '+(account(app,'Role') if mode=='ONE' else mode)+' TO '+target
    if action.endswith('role'):
        body = account(app,'Assigned role name')
        if grant and app.ask('Allow role delegation? [y/N]').lower()=='y':
            return 'GRANT '+body+' TO '+target+' WITH ADMIN OPTION'
    else:
        privileges = [x.strip().upper() for x in field(app,'Privileges separated by commas, e.g. SELECT,UPDATE').split(',')]
        allowed = set('SELECT INSERT UPDATE DELETE CREATE DROP INDEX ALTER EXECUTE REFERENCES TRIGGER EVENT PROCESS RELOAD FILE SHUTDOWN SUPER REPLICATION_SLAVE_ADMIN'.split())
        allowed.update(['ALL PRIVILEGES','CREATE USER','CREATE ROLE','DROP ROLE','CREATE VIEW','SHOW VIEW',
                        'CREATE ROUTINE','ALTER ROUTINE','CREATE TEMPORARY TABLES','LOCK TABLES','SHOW DATABASES',
                        'REPLICATION CLIENT','REPLICATION SLAVE','CREATE TABLESPACE','SYSTEM_USER','ROLE_ADMIN'])
        if not set(privileges)<=allowed:
            raise ValueError('Unsupported privilege. Use a reviewed SQL batch for other server-specific grants.')
        scope = field(app,'GLOBAL, DATABASE, TABLE, COLUMN, FUNCTION or PROCEDURE','DATABASE').upper()
        if scope not in ('GLOBAL','DATABASE','TABLE','COLUMN','FUNCTION','PROCEDURE'):
            raise ValueError('Invalid scope.')
        resource = '*.*'
        if scope!='GLOBAL':
            db = field(app,'Database')
            if scope=='DATABASE' and any(s in db for s in ('%','_','\\')):
                raise ValueError('Database grant patterns need manual review in the SQL editor.')
            resource = core.ident(db)+'.'+('*' if scope=='DATABASE' else core.ident(field(app,'Object name')))
        if scope in ('FUNCTION','PROCEDURE'):
            resource = scope+' '+resource
        if scope=='COLUMN':
            column = core.ident(field(app,'Column'))
            privileges = [x+' ('+column+')' for x in privileges]
        body = ', '.join(privileges)+' ON '+resource
        if grant and app.ask('Allow privilege delegation? [y/N]').lower()=='y':
            return 'GRANT '+body+' TO '+target+' WITH GRANT OPTION'
    return ('GRANT '+body+' TO ' if grant else 'REVOKE '+body+' FROM ')+target


def manage(app,c,session,name):
    from db_client import pick,results,receipt,safe
    sql = c['engine']=='mysql'
    choices = ACTIONS+(['Set default roles','Lock user','Unlock user','Rename account or role'] if sql else [])
    _,action = pick(app,'Users and roles | '+safe(c['host']),['Bulk grants and super administrator','Browse roles and privileges','My grants and delegation rights']+choices)
    if not action:
        return
    import db_grants
    try:
        if action=='Bulk grants and super administrator':
            return db_grants.bulk(app,c,session)
        if action=='My grants and delegation rights':
            return db_grants.my_grants(app,c,session)
        if action=='Browse roles and privileges':
            return db_grants.catalog(app,c,session,name)
        if action in ('Grant role','Revoke role','Grant privileges','Revoke privileges','Set default roles','Inspect grants'):
            if sql:
                db,plan = None,db_grants.sql_change(app,c,session,action,name)
                if isinstance(plan,tuple):
                    return db_grants.apply_batch(app,c,session,plan[0],[(None,q) for q in plan[1]],'bulk')
            else:
                db,plan = db_grants.mongo_change(app,c,session,action,name or 'admin')
        else:
            db = None if sql else field(app,'Database owning the user or role',name or 'admin')
            if sql and c.get('server')=='mariadb' and action in ('Create role','Drop role'):
                plan = action.upper()+' '+core.ident(field(app,'Role name'))
            elif sql and c.get('server')=='mariadb' and action in ACTIONS[:2]:
                plan = 'SELECT User,Host,is_role,plugin FROM mysql.user' if action==ACTIONS[0] else 'SELECT User,Host,Role,Admin_option FROM mysql.roles_mapping'
            else:
                plan = mysql_plan(app,action) if sql else mongo_plan(app,action,db)
    except db_grants.Cancel:
        return
    write = action not in ACTIONS[:3]
    if write:
        from db_client import notice
        import json
        notice('Review '+action+' | Q to decide',safe(c['host'])+' '+str(c['port'])+' '+safe(db or '')+
               '\n'+(plan if sql else json.dumps(plan,indent=2,ensure_ascii=False)))
        if app.ask('Apply change now? Check admin recovery access first [y/N]').lower()!='y':
            return
    if write and not sql and not before_change(app,c):
        return
    secret = password(app) if action in ('Create user','Set password') else None
    if sql:
        with closing(session.db.cursor()) as cur:
            if secret:
                cur.execute(plan+' IDENTIFIED BY %s',(secret,))
            else:
                cur.execute(plan)
            if c.get('server')=='mariadb':
                keys = [d[0] for d in cur.description or ()]
                rows = [dict(zip(keys,row)) for row in cur.fetchall()] if keys else []
            else:
                rows = [dict(zip(cur.column_names,row)) for row in cur.fetchall()] if cur.with_rows else []
    else:
        if secret:
            plan['pwd'] = secret
        reply = session.db[db].command(plan)
        rows = reply.get('users',reply.get('roles',[]))
    receipt(app,'database-access',True)
    results(app,action,[{'Result':'Applied. Inspect grants to verify.'}] if write else rows)


def check_native(options,host="127.0.0.1",port=27017,managed_tls=False):
    parsed = options['parsed']
    net = parsed.get('net',{})
    if (parsed.get('config')!='/etc/mongod.conf' or parsed.get('replication') or parsed.get('sharding')
            or net.get('bindIp') not in (host,'localhost') or net.get('port',27017)!=port
            or parsed.get('security') or (net.get('tls') and not managed_tls)):
        raise ValueError('Only a standalone loopback mongod with matching /etc/mongod.conf settings is supported.')


def secure(app,engine):
    from db_client import drivers,notice,receipt
    from db_listener import auth_endpoint,diagnostic,ensure_running
    host,port = auth_endpoint(engine)
    if not ensure_running(app,engine):
        return
    if engine=='mysql':
        exe = shutil.which('mysql_secure_installation')
        if not exe:
            raise ValueError('Install the MySQL server utilities including mysql_secure_installation on this server.')
        print('Local MySQL hardening. Review root authentication, anonymous accounts, remote root and test database removal.')
        if app.ask('Run '+exe+' interactively? [y/N]').lower()=='y':
            args = [exe,'--no-defaults','--host=localhost']
            if app.ask(f'Use TCP {host}:{port} instead of the local socket? [y/N]').lower()=='y':
                args = [exe,'--no-defaults','--host='+host,'--port='+str(port)]
            subprocess.run(args,check=True)
            receipt(app,'mysql-hardening',True)
            notice('Utility completed','Connect with B and inspect accounts and grants with U.')
        return
    if not drivers(app,engine,True,connecting=True):
        return
    from mongo_tls import managed
    tls = managed(host,port)
    from pymongo import MongoClient
    from pymongo.errors import OperationFailure,PyMongoError
    def local(**kwargs):
        return MongoClient(host,port,directConnection=True,serverSelectionTimeoutMS=4000,**tls,**kwargs)
    with local() as client:
        try:
            options = client.admin.command('getCmdLineOpts')
        except OperationFailure as exc:
            if exc.code!=13:
                raise
            print('Anonymous administration denied. Existing users need their MongoDB login. This cannot reset a password.')
            if app.ask('New standalone server with no users or roles? Try first local administrator setup [y/N]').lower()=='y':
                if not before_change(app):
                    return
                user = field(app,'New administrator username')
                secret = password(app)
                try:
                    client.admin.command('createUser',user,pwd=secret,roles=[{'role':'userAdminAnyDatabase','db':'admin'}])
                except OperationFailure as denied:
                    if denied.code!=13:
                        raise
                    notice('First user creation denied','An administrator may already exist. Ask an authorized administrator to use U > Set password.')
                    return
                notice('Administrator created','User management only. Use B on loopback with authentication database admin, then P for application data access.')
            elif app.ask('Sign in locally to grant data access to an existing administrator? [y/N]').lower()=='y':
                user = field(app,'Existing username in admin','admin')
                secret = app.ask('Database password',secret=True)
                c = dict(engine=engine,user=user,host=host,port=port,auth='admin',
                         tls=bool(tls),ca=tls.get('tlsCAFile',''))
                with local(username=user,password=secret,authSource='admin') as authenticated:
                    mongo_data_access(app,c,core.Mongo(authenticated))
            else:
                notice('Existing accounts','Use B with the MongoDB username and the database where it was created. An authorized administrator can use U > Set password.')
            return
        except PyMongoError as exc:
            raise ValueError(diagnostic(engine,host,port)) from exc
        if not sys.platform.startswith('linux'):
            raise ValueError('Automatic restart requires native Linux systemd. Use the MongoDB access control guide for this platform.')
        check_native(options,host,port,bool(tls))
        path = Path('/etc/mongod.conf')
        if path.is_symlink() or path.stat().st_uid!=0 or path.stat().st_mode & 0o022:
            raise ValueError('Expected a root-owned protected /etc/mongod.conf.')
        original = path.read_bytes()
        if re.search(rb'(?m)^\s*(?:security\s*:|\.\.\.|---)',original):
            raise ValueError('Review existing YAML security settings or document markers manually.')
        def pid():
            return int(subprocess.check_output(['/usr/bin/systemctl','show','mongod.service','-p','MainPID','--value']))
        server = client.admin.command('serverStatus')['pid']
        if pid()!=server:
            raise ValueError('Listener does not match mongod.service.')
        users = client.admin.command('usersInfo',1)['users']
        print('Anonymous administration is possible. Local admin accounts:',len(users))
        for account in users:
            print('Admin database user:',repr(account['user']))
        if not before_change(app):
            return
        user = field(app,'Administrator in admin | existing name or new first administrator')
        existing = next((x for x in users if x['user']==user),None)
        if existing:
            secret = app.ask('Existing administrator password',secret=True)
        else:
            if users:
                raise ValueError('Use an existing admin account. Review users with B and U first.')
            if app.ask('Create '+user+' with userAdminAnyDatabase in admin? [y/N]').lower()!='y':
                return
            secret = password(app)
            client.admin.command('createUser',user,pwd=secret,roles=[{'role':'userAdminAnyDatabase','db':'admin'}])
            print('Account created for user management only. After enabling authorization, reconnect locally with B then P to grant data access.')
    def verify():
        with local(username=user,password=secret,authSource='admin') as client:
            info = client.admin.command('connectionStatus')['authInfo']
            if not any(x['user']==user and x['db']=='admin' for x in info['authenticatedUsers']) or not any(
                    r['db']=='admin' and r['role'] in ('root','userAdminAnyDatabase') for r in info['authenticatedUserRoles']):
                raise ValueError('Could not verify an admin with root or userAdminAnyDatabase. No restart requested.')
    verify()
    suffix = '.before-auth-'+str(time.time_ns())
    backup = str(path)+suffix
    print('Verified login. Enable security.authorization and restart mongod.service. Existing apps will need credentials.')
    print('Back up data first. Config backup:',backup)
    if app.ask('Enable access control and restart now? [y/N]').lower()!='y':
        return
    if path.read_bytes()!=original or pid()!=server:
        raise ValueError('Configuration or service changed. Review again.')
    import os
    sudo = ['/usr/bin/sudo'] if os.geteuid() else []
    try:
        subprocess.run(sudo+['/usr/bin/sed','-i'+suffix,r'$a\security:\n  authorization: enabled',str(path)],check=True)
        subprocess.run(sudo+['/usr/bin/systemctl','restart','mongod.service'],check=True)
        verify()
        with local() as client:
            try:
                client.admin.command('usersInfo',1)
            except OperationFailure as exc:
                if exc.code!=13:
                    raise
            else:
                raise ValueError('Anonymous user listing still permitted.')
    except (OSError,subprocess.SubprocessError,PyMongoError,ValueError) as exc:
        raise ValueError('Setup incomplete. Check mongod.service and /etc/mongod.conf. Original config if created: '+backup+
                         '. Keep access restricted during recovery.') from exc
    receipt(app,'mongodb-authorization',True)
    notice('Authorization verified','B connects using the administrator in admin. U manages users and roles. Grant a separate account the required data roles.')


def test_anonymous(app):
    from db_listener import auth_endpoint,ensure_running,diagnostic
    from db_client import drivers,notice,receipt,browse
    host,port = auth_endpoint('mongodb')
    if not ensure_running(app,'mongodb') or not drivers(app,'mongodb',True,connecting=True):
        return
    from mongo_tls import managed
    tls = managed(host,port)
    from pymongo import MongoClient
    from pymongo.errors import OperationFailure,ConnectionFailure
    with MongoClient(host,port,directConnection=True,serverSelectionTimeoutMS=8000,**tls) as client:
        try:
            client.admin.command('ping')
            names = client.list_database_names()
        except OperationFailure as exc:
            receipt(app,'anonymous-test',False)
            if exc.code!=13:
                raise
            notice('Anonymous access denied','MongoDB responded. Use B with your database username and password.')
            return
        except ConnectionFailure as exc:
            receipt(app,'anonymous-test',False)
            raise ValueError(diagnostic('mongodb',host,port)) from exc
        receipt(app,'anonymous-test',True)
        print(f'{host}:{port} | Ping and listing succeeded without credentials. {len(names)} visible databases.')
        if app.ask('Browse this connection without credentials? [y/N]').lower()=='y':
            c = core.profile('mongodb',host,port,'','admin',bool(tls),tls.get('tlsCAFile',''))
            browse(app,c,None,core.Mongo(client))
