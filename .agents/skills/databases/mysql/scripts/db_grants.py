# SPDX-License-Identifier: GPL-3.0-only
"""Interactive access catalogs. Only the caller executes the reviewed write."""
from contextlib import closing
import json
import re

import db_core as core
from runtime import ui, Jump


class Cancel(Exception):
    pass


@ui.screen()
def choose(app,title,rows,*,many=False,manual=None,current=None):
    """Rows are (opaque value, name, scope, description, optional detail)."""
    from db_client import key_frame,notice,safe
    query = ''
    pos = 0
    marked = set()
    while True:
        visible = [i for i,r in enumerate(rows) if query.casefold() in ' '.join(map(str,r[1:4])).casefold()]
        width,height = ui.size()
        height = max(1,height-1)
        start = pos//height*height
        n,s = min(32,max(12,width//3)),min(28,max(10,width//4))
        def line(name,scope,description):
            def fit(x,w):
                x = safe(x)
                return x.ljust(w) if len(x)<=w else x[:w-1]+'~'
            return fit(name,n)+' | '+fit(scope,s)+' | '+safe(description)
        body = ['      '+line('Name','Scope / status','Description')]
        for i in visible[start:start+height]:
            prefix = '> ' if i==visible[pos] else '  '
            body.append(prefix+('[x] ' if i in marked else '[ ] ' if many else '    ')+line(*rows[i][1:4]))
        hints = ['Enter choose','/ Search','D Details','B Cancel']
        if many:
            hints.insert(0,'Space mark')
        if current is not None:
            hints.insert(1,'G Current grants')
        if manual:
            hints.insert(1,'T Type name')
        status = f'{len(visible)} matches | {len(marked)} marked | Filter {query}' if visible else 'No visible matches. Clear / search or go back.'
        hit = key_frame(title,body,status,hints,pos,len(visible))
        if hit in ('B','Q','ESC','BACK','X'):
            raise Cancel
        if hit=='/':
            query,pos = app.ask('Find name, scope or description'),0
        elif hit=='T' and manual:
            value = manual()
            if not value:
                raise Cancel
            return [value] if many else value
        elif hit=='G' and current is not None:
            notice('Current grants',current)
        elif hit in ('ENTER','') and many and marked:
            return [rows[i][0] for i in sorted(marked)]
        elif visible:
            i = visible[pos]
            r = rows[i]
            if hit in ('ENTER',''):
                return [r[0]] if many else r[0]
            if hit in (' ','SPACE') and many:
                marked.symmetric_difference_update({i})
            elif hit=='D':
                notice(safe(r[1])+' | '+safe(r[2]),safe(r[3])+('\n\n'+str(r[4]) if len(r)>4 else ''))
            else:
                pos = ui.move(hit,pos,height,len(visible))


def optional(fn):
    try:
        return fn()
    except Exception as exc:
        if isinstance(exc,Jump) or (getattr(exc,'code',None) not in (13,59,8000)
                and getattr(exc,'errno',None) not in (1044,1142,1146,1227,1054,1064)):
            raise
        return None


def names(app,title,items,default=None,description=''):
    items = list(dict.fromkeys(([default] if default else [])+sorted(items or [])))
    return choose(app,title,[(v,v,'',description) for v in items],
                  manual=lambda:app.ask('Name (blank cancels)').strip())


def database(app,session,default=None,label='Choose database'):
    return names(app,label+' | T new or hidden database',
                 optional(session.databases),default,'Select this database')


DB_ROLES = {
    'read':'Read documents and list collections. Cannot insert or update.',
    'readWrite':'Read and change documents, create collections and indexes. Suitable for JSON merge.',
    'dbAdmin':'Manage indexes, schema validation and database maintenance. Can drop the database.',
    'userAdmin':'Manage users and roles in this database. Can delegate powerful access.',
    'dbOwner':'Combines readWrite, dbAdmin and userAdmin. Full database control.',
    'enableSharding':'Enable sharding and shard collections in this database.'
}
ADMIN_ROLES = {
    'readAnyDatabase':'Read across databases except local and config.',
    'readWriteAnyDatabase':'Write across databases except local and config. Prefer a scoped role.',
    'userAdminAnyDatabase':'Manage accounts and roles across databases. Does not itself grant application data access.',
    'dbAdminAnyDatabase':'Database administration across databases except local and config.',
    'clusterMonitor':'Read operational and monitoring information.',
    'hostManager':'Manage server processes and maintenance, including shutdown.',
    'clusterAdmin':'Broad cluster management, monitoring and host administration.',
    'backup':'Read data needed for a full logical backup.',
    'restore':'Restore logical backups. Some restore options need extra privileges.',
    'root':'Broad system and data administration. Avoid for routine imports.',
    'directShardOperations':'Run maintenance operations directly against shards. High risk.',
    'clusterManager':'Manage replica sets and sharded cluster configuration.'
}
ACTIONS = {
    'find':'Read matching documents.', 'insert':'Add new documents.', 'update':'Modify existing documents.',
    'remove':'Delete documents.', 'listCollections':'Inspect collection names and metadata. Required by the restore check.',
    'createCollection':'Create a collection.', 'dropCollection':'Delete a collection and its documents.',
    'createIndex':'Build an index.', 'dropIndex':'Remove an index.', 'listIndexes':'Inspect collection indexes.',
    'collStats':'Read collection statistics.', 'dbStats':'Read database statistics.',
    'dropDatabase':'Delete the whole database. Required for replacement, not merge.',
    'collMod':'Change collection settings and validators.', 'validate':'Check collection integrity.',
    'bypassDocumentValidation':'Allow writes that bypass schema validation.',
    'createUser':'Create a database account.', 'dropUser':'Delete a database account.',
    'changePassword':'Reset an account password.', 'viewUser':'Inspect user definitions.',
    'viewRole':'Inspect roles and their privileges.', 'grantRole':'Assign roles and delegate privileges.',
    'revokeRole':'Remove assigned roles or privileges.', 'createRole':'Define custom roles.',
    'dropRole':'Delete a custom role.', 'changeCustomData':'Edit account metadata.',
    'renameCollectionSameDB':'Rename a collection in the same database.',
    'changeStream':'Subscribe to change events with the necessary read rights.',
    'convertToCapped':'Convert a collection to a size-limited collection.',
    'killCursors':'Close database cursors.', 'indexStats':'Read index usage statistics.',
    'listDatabases':'List database names across the server.', 'serverStatus':'Inspect server health.',
    'inprog':'Inspect running operations.', 'killop':'Stop a running operation.',
    'replSetGetStatus':'Check replica set health.', 'shutdown':'Stop the database server.',
    'getParameter':'Inspect server configuration parameters.', 'setParameter':'Change server configuration parameters.',
    'getLog':'Read server logs.', 'getCmdLineOpts':'Inspect server startup settings.'
}
CLUSTER = set('listDatabases serverStatus inprog killop replSetGetStatus shutdown getParameter setParameter getLog getCmdLineOpts'.split())
COLLECTION = set('find insert update remove createCollection dropCollection createIndex dropIndex listIndexes collStats collMod validate bypassDocumentValidation changeStream convertToCapped killCursors indexStats'.split())


def describe(action):
    return ACTIONS.get(action,'MongoDB action: '+re.sub('([A-Z])',r' \1',action).lower()+'. Review the server role details.')


def mongo_roles(session,db):
    result = optional(lambda:session.db[db].command({'rolesInfo':1,'showBuiltinRoles':True,'showPrivileges':True}))
    if result is not None:
        return result['roles']
    return [dict(role=r,db=db,isBuiltin=True,offline=True) for r in list(DB_ROLES)+(list(ADMIN_ROLES) if db=='admin' else [])]


def role_rows(roles,assigned=()):
    rows = []
    for role in roles:
        key = role['role']
        db = role['db']
        builtin = role.get('isBuiltin')
        kind = 'Reference' if role.get('offline') else 'Built-in' if builtin else 'Custom'
        if (key,db) in assigned:
            kind = 'Assigned'
        privs = role.get('inheritedPrivileges',role.get('privileges',[]))
        actions = sorted({a for p in privs for a in p['actions']})
        desc = (DB_ROLES.get(key) or ADMIN_ROLES.get(key)) if builtin else None
        desc = desc or (', '.join(actions) if actions else 'Inspect role memberships and privileges with D.')
        details = '\n'.join(a+' | '+describe(a) for a in actions)+'\n'+json.dumps(role,indent=2,default=str)
        rows.append(((key,db),key,kind+' / '+db,desc,details))
    return sorted(rows,key=lambda r:(r[1] not in ('read','readWrite'),r[1].lower()))


def mongo_target(app,c,session,db,role):
    if role:
        rows = role_rows([r for r in mongo_roles(session,db) if not r.get('isBuiltin')])
        return choose(app,'Custom role to modify | '+db,rows,manual=lambda:(app.ask('Custom role name'),db))[0]
    reply = optional(lambda:session.db[db].command({'usersInfo':1,'showCredentials':False}))
    users = {v['user']:', '.join(r['role']+'@'+r['db'] for r in v['roles']) for v in (reply or {}).get('users',[])}
    if db==c['auth'] and c['user']:
        users.setdefault(c['user'],'Connected account')
    return choose(app,'User to modify | '+db,[(u,u,db,v or 'No assigned roles') for u,v in sorted(users.items())],
                  manual=lambda:app.ask('Username'))


def mongo_change(app,c,session,action,default):
    grant = action.startswith('Grant')
    membership = action.endswith('role') or action=='Inspect grants'
    role = not membership or choose(app,'Choose a user or a custom role',[
        ('user','User','Account','Assign membership directly to an account.'),
        ('role','Role','Group','A custom role can inherit other roles.')])=='role'
    db = database(app,session,default if role else c['auth'],'Database owning the role' if role else 'Authentication database of the user')
    target = mongo_target(app,c,session,db,role)
    if not target:
        raise Cancel
    reply = optional(lambda:session.db[db].command({'rolesInfo' if role else 'usersInfo':target,'showPrivileges':True}))
    entries = (reply or {}).get('roles' if role else 'users',[])
    info = entries[0] if entries else {}
    current = json.dumps({k:info[k] for k in ('roles','inheritedRoles','privileges','inheritedPrivileges') if k in info},indent=2,default=str) if info else 'Cannot inspect current grants with this login.'
    if action=='Inspect grants':
        from db_client import notice
        notice('Current grants | '+target,current)
        raise Cancel
    if membership:
        assigned = {(r['role'],r['db']) for r in info.get('roles',[])}
        if not grant and info:
            rows = role_rows([dict(role=k,db=d,isBuiltin=k in DB_ROLES or d=='admin' and k in ADMIN_ROLES) for k,d in assigned],assigned)
        else:
            source = database(app,session,default or db,'Role database | Choose the destination for readWrite') if not role or db=='admin' else db
            rows = role_rows(mongo_roles(session,source),assigned)
            rows = [r for r in rows if not role or r[0]!=(target,db)]
        picks = choose(app,action+' | '+target+' | T for a role on a restricted server',rows,many=True,current=current,
                       manual=(lambda:(app.ask('Role name'),source)) if grant or not info else None)
        if grant:
            picks = [p for p in picks if p not in assigned]
        if not picks:
            from db_client import notice
            notice('Already assigned','All selected roles are already assigned directly. No changes made.')
            raise Cancel
        if any(not k for k,d in picks):
            raise Cancel
        key = ('grantRolesTo' if grant else 'revokeRolesFrom')+('Role' if role else 'User')
        return db,{key:target,'roles':[dict(role=k,db=d) for k,d in picks]}
    scope = choose(app,'Privilege scope for '+target,[(v,v,'Resource',label) for v,label in [
        ('DATABASE','All ordinary collections in one database'),('COLLECTION','One named collection')]+
        ([('ALL','All ordinary databases and collections'),('CLUSTER','Server-wide administration')] if db=='admin' else [])])
    if scope=='CLUSTER':
        resource = {'cluster':True}
    else:
        name = '' if scope=='ALL' else database(app,session,db) if db=='admin' else db
        resource = dict(db=name,collection=names(app,'Collection',optional(lambda:session.objects(name))) if scope=='COLLECTION' else '')
    existing = {a for p in info.get('privileges',[]) if p['resource']==resource for a in p['actions']}
    allowed = CLUSTER if scope=='CLUSTER' else COLLECTION if scope=='COLLECTION' else set(ACTIONS)-CLUSTER
    for r in mongo_roles(session,db):
        for p in r.get('privileges',[]):
            res = p['resource']
            if res.get('anyResource') or bool(res.get('cluster'))!=(scope=='CLUSTER'):
                continue
            if scope!='COLLECTION' or res.get('collection'):
                allowed = allowed.union(p['actions'])
    options = allowed-existing if grant else existing if info else allowed
    picks = choose(app,action+' | '+target,[(a,a,scope,describe(a)) for a in sorted(options)],many=True,current=current,
                   manual=lambda:app.ask('MongoDB action'))
    if not all(re.fullmatch('[A-Za-z][A-Za-z0-9]*',a) for a in picks):
        raise ValueError('Invalid action name.')
    return db,{'grantPrivilegesToRole' if grant else 'revokePrivilegesFromRole':target,
               'privileges':[dict(resource=resource,actions=picks)]}


SQL_HELP = {
    'SELECT':'Read rows.', 'INSERT':'Add rows.', 'UPDATE':'Modify existing rows.', 'DELETE':'Remove rows.',
    'CREATE':'Create databases or tables within scope.', 'DROP':'Remove databases, tables or views within scope.',
    'ALTER':'Change table definitions.', 'INDEX':'Create or remove indexes.', 'REFERENCES':'Define foreign keys.',
    'TRIGGER':'Create, remove or use triggers.', 'CREATE VIEW':'Create views.', 'SHOW VIEW':'Inspect view definitions.',
    'EXECUTE':'Run stored routines.', 'CREATE ROUTINE':'Define stored procedures and functions.',
    'ALTER ROUTINE':'Change or remove stored routines.', 'EVENT':'Manage scheduled events.',
    'CREATE TEMPORARY TABLES':'Create session-local temporary tables.', 'LOCK TABLES':'Acquire explicit table locks.',
    'CREATE USER':'Manage accounts.', 'CREATE ROLE':'Create roles.', 'DROP ROLE':'Remove roles.',
    'SHOW DATABASES':'See all database names.', 'PROCESS':'Inspect other sessions and running statements.',
    'FILE':'Read or write server files subject to server restrictions.', 'RELOAD':'Perform administrative flush operations.',
    'SUPER':'Broad legacy administration. Prefer a narrower privilege.', 'SHUTDOWN':'Stop the server.',
    'CREATE TABLESPACE':'Manage tablespaces.', 'REPLICATION CLIENT':'Inspect replication status.',
    'REPLICATION SLAVE':'Read binary log events for replication.', 'ROLE_ADMIN':'Manage role assignments.',
    'SYSTEM_USER':'Manage protected accounts with appropriate privileges.',
    'REPLICATION_SLAVE_ADMIN':'Control replica operations.',
    'ALL PRIVILEGES':'Every applicable privilege at this scope except delegation. Review carefully.'
}
SQL_SCOPE = {
    'COLUMN':set('SELECT INSERT UPDATE REFERENCES'.split()),
    'TABLE':set('SELECT INSERT UPDATE DELETE CREATE DROP ALTER INDEX REFERENCES TRIGGER'.split())|{'CREATE VIEW','SHOW VIEW'},
    'FUNCTION':{'EXECUTE','ALTER ROUTINE'},'PROCEDURE':{'EXECUTE','ALTER ROUTINE'}
}
SQL_SCOPE['DATABASE'] = SQL_SCOPE['TABLE']|SQL_SCOPE['FUNCTION']|{'CREATE ROUTINE','EVENT','CREATE TEMPORARY TABLES','LOCK TABLES'}


def query(session,sql):
    # SHOW statements are not portable through prepared cursors.
    with closing(session.db.cursor()) as cur:
        cur.execute(sql)
        return [tuple(row) for row in cur.fetchall()]


def privilege_rows(session,scope):
    live = optional(lambda:query(session,'SHOW PRIVILEGES'))
    catalog = {}
    for name,context,description in live or []:
        name = name.upper()
        if name in ('GRANT OPTION','USAGE','PROXY') or not re.fullmatch('[A-Z][A-Z0-9_]*( [A-Z0-9_]+)*',name):
            continue
        catalog[name] = (context,description)
    if not catalog:
        catalog = {p:('Reference',v) for p,v in SQL_HELP.items()}
    if scope!='COLUMN':
        catalog['ALL PRIVILEGES'] = (scope,SQL_HELP['ALL PRIVILEGES'])
    return [(p,p,scope if live else 'Reference',SQL_HELP.get(p) or desc or context,'Scope: '+scope+'\nServer context: '+str(context)+'\n'+str(desc))
            for p,(context,desc) in sorted(catalog.items(),key=lambda item:(item[0]!='SELECT',item[0]=='ALL PRIVILEGES',item[0]))
            if scope=='GLOBAL' or p in SQL_SCOPE[scope] or (p=='ALL PRIVILEGES' and scope!='COLUMN')]


def sql_account(user,host):
    if not user.isprintable() or not host.isprintable() or '\\' in user+host:
        raise ValueError('Unsupported account or host. Use the reviewed SQL editor.')
    return "'"+user.replace("'","''")+"'@'"+host.replace("'","''")+"'"


def sql_accounts(session,maria):
    if maria:
        data = optional(lambda:query(session,'SELECT User,Host,is_role FROM mysql.user ORDER BY User,Host'))
        return [(core.ident(u) if flag=='Y' else sql_account(u,h),u,'Role' if flag=='Y' else h,
                 'MariaDB role' if flag=='Y' else 'Login account') for u,h,flag in data or [] if u and (h or flag=='Y')]
    data = optional(lambda:query(session,'SELECT User,Host,account_locked FROM mysql.user ORDER BY User,Host'))
    edges = optional(lambda:query(session,'SELECT FROM_USER,FROM_HOST,TO_USER,TO_HOST FROM mysql.role_edges'))
    roles = {(u,h) for u,h,_,_ in edges or []}
    users = {(u,h):flag for u,h,flag in data or [] if u and h}
    for pair in roles:
        users.setdefault(pair,'?')
    return [(sql_account(u,h),u,h,'Granted as role' if (u,h) in roles else
             'Locked account / possible role' if flag=='Y' else 'Account / possible role')
            for (u,h),flag in users.items()]


def grants(session,target):
    data = optional(lambda:query(session,'SHOW GRANTS FOR '+target))
    if data is None:
        return 'SHOW GRANTS unavailable with this login.'
    return '\n'.join(re.split(r'(?i)\s+IDENTIFIED\s+',str(row[0]))[0] for row in data)


def sql_change(app,c,session,action,default):
    from db_access import account
    maria = c.get('server')=='mariadb'
    accounts = sql_accounts(session,maria)
    def manual():
        if maria and app.ask('MariaDB role instead of login account? [y/N]').lower()=='y':
            return core.ident(app.ask('Role name'))
        return account(app,'Account name')
    target = choose(app,'Target account or role | T if account listing is restricted',accounts,manual=manual)
    existing = grants(session,target)
    grant = action.startswith('Grant')
    if action=='Inspect grants':
        from db_client import notice
        notice('Current grants | '+target,existing)
        raise Cancel
    if action.endswith('role') or action=='Set default roles':
        if maria:
            edges = optional(lambda:query(session,'SELECT Role,User,Host FROM mysql.roles_mapping'))
            assigned = {core.ident(r) for r,u,h in edges or []
                        if (sql_account(u,h) if h else core.ident(u))==target}
        else:
            edges = optional(lambda:query(session,'SELECT FROM_USER,FROM_HOST,TO_USER,TO_HOST FROM mysql.role_edges'))
            assigned = {sql_account(r,h) for r,h,u,host in edges or [] if sql_account(u,host)==target}
        roles = []
        for value,label,scope,description in accounts:
            if value==target or (maria and scope!='Role'):
                continue
            if value in assigned:
                description = 'Assigned directly | '+description
            elif edges is not None and not grant:
                continue
            roles.append((value,label,scope,description))
        roles.sort(key=lambda r:('Assigned directly' not in r[3],'Granted as role' not in r[3],r[1]))
        if action=='Set default roles':
            choices = [('NONE','NONE','','Disable automatic role activation'),('ONE','ONE','','Select one granted role')]
            if not maria:
                choices.append(('ALL','ALL','','Activate all assigned roles on login'))
            mode = choose(app,'Default roles',choices,current=existing)
            if mode!='ONE':
                return 'SET DEFAULT ROLE '+mode+' '+('FOR ' if maria else 'TO ')+target
        def role_name():
            return core.ident(app.ask('Role name')) if maria else account(app,'Role name')
        while True:
            body = choose(app,'Choose role | '+target+' | G shows current grants',roles,current=existing,manual=role_name)
            from db_client import notice
            notice('Role grants | '+body,grants(session,body))
            if app.ask('Use this role? [y/N]').lower()=='y':
                break
        if action=='Set default roles':
            return 'SET DEFAULT ROLE '+body+(' FOR ' if maria else ' TO ')+target
        extra = ' WITH ADMIN OPTION' if grant and app.ask('Allow role delegation? [y/N]').lower()=='y' else ''
    else:
        scope = choose(app,'Privilege scope | '+target,[(k,k,'Scope',desc) for k,desc in [
            ('DATABASE','All objects in one database'),('TABLE','One table or view'),('COLUMN','One table column'),
            ('FUNCTION','One stored function'),('PROCEDURE','One stored procedure'),('GLOBAL','Entire server, including future databases')]],current=existing)
        resource = '*.*'
        if scope!='GLOBAL':
            db = database(app,session,default)
            if scope=='DATABASE' and any(ch in db for ch in ('%','_','\\')):
                raise ValueError('Database grant patterns need manual review in the SQL editor.')
            resource = core.ident(db)+'.*'
            if scope!='DATABASE':
                if scope in ('FUNCTION','PROCEDURE'):
                    items = optional(lambda:[r['ROUTINE_NAME'] for r in session.rows(
                        'SELECT ROUTINE_NAME FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA=? AND ROUTINE_TYPE=?',[db,scope])])
                else:
                    items = optional(lambda:session.objects(db))
                obj = names(app,scope if scope!='COLUMN' else 'Table',items)
                resource = core.ident(db)+'.'+core.ident(obj)
                if scope in ('FUNCTION','PROCEDURE'):
                    resource = scope+' '+resource
                if scope=='COLUMN':
                    column = core.ident(names(app,'Column',optional(lambda:session.fields(db,obj))))
        privileges = choose(app,action+' on '+resource+' | '+target,privilege_rows(session,scope),many=True,current=existing)
        if 'ALL PRIVILEGES' in privileges and len(privileges)>1:
            raise ValueError('Choose ALL PRIVILEGES alone or select individual privileges.')
        if scope=='COLUMN':
            privileges = [p+' ('+column+')' for p in privileges]
        body = ', '.join(privileges)+' ON '+resource
        extra = ' WITH GRANT OPTION' if grant and app.ask('Allow privilege delegation? [y/N]').lower()=='y' else ''
    return ('GRANT '+body+' TO ' if grant else 'REVOKE '+body+' FROM ')+target+extra


def catalog(app,c,session,default):
    from db_client import notice
    sql = c['engine']=='mysql'
    if sql:
        kind = choose(app,'Access catalog',[
            ('roles','Accounts and roles','Server','Choose an account to inspect its grants.'),
            ('priv','Privileges','Server','Explore privileges reported by this server.')])
        if kind=='roles':
            accounts = sql_accounts(session,c.get('server')=='mariadb')
            while True:
                target = choose(app,'Accounts and roles | Enter shows grants',accounts)
                notice('Grants | '+target,grants(session,target))
        rows = privilege_rows(session,'GLOBAL')
    else:
        db = database(app,session,default or 'admin')
        roles = mongo_roles(session,db)
        kind = choose(app,'Access catalog | '+db,[
            ('roles','Roles','Database','Browse built-in roles, custom roles and their privileges.'),
            ('actions','Privilege actions','Reference','Inspect action names and descriptions.')])
        sources = {a:set() for a in ACTIONS}
        for r in roles:
            for p in r.get('inheritedPrivileges',r.get('privileges',[])):
                for a in p['actions']:
                    sources.setdefault(a,set()).add(r['role'])
        rows = role_rows(roles) if kind=='roles' else [
            (a,a,'Cluster' if a in CLUSTER else 'Action',describe(a),
             'Reported by roles: '+', '.join(sorted(owners)) if owners else 'Reference only for this database.')
            for a,owners in sorted(sources.items())]
    while True:
        key = choose(app,'Access catalog | Enter for details',rows)
        row = next(r for r in rows if r[0]==key)
        notice(row[1]+' | '+row[2],row[3]+('\n\n'+row[4] if len(row)>4 else ''))


def my_grants(app,c,session):
    from db_client import notice
    if c['engine']=='mysql':
        text = grants(session,'CURRENT_USER')
        notice('My grants | '+c.get('server','mysql'),text+
               '\n\nWITH GRANT OPTION permits delegation in the indicated scope. WITH ADMIN OPTION applies to role membership. '
               'Check active roles and administrative privileges before changing grants.')
        return
    info = session.db.admin.command({'connectionStatus':1,'showPrivileges':True})['authInfo']
    rows = []
    for item in info.get('authenticatedUserPrivileges',[]):
        resource = json.dumps(item['resource'],ensure_ascii=False)
        for action in item['actions']:
            rows.append((len(rows),action,resource,describe(action)))
    if not rows:
        notice('My effective privileges','No effective privileges reported. Check the signed-in account.')
        return
    rows.sort(key=lambda r:(r[1] not in ('grantRole','revokeRole'),r[1]))
    while True:
        key = choose(app,'My privileges | grantRole and revokeRole control delegation',rows)
        row = next(r for r in rows if r[0]==key)
        notice(row[1],row[2]+'\n'+row[3])
