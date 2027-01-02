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
    explicit = False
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
            hints[:0] = ['Space toggle','A All matches','U Clear all']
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
        elif many and hit in ('A','U'):
            explicit = True
            if hit=='A':
                marked.update(visible)
            else:
                marked.clear()
        elif hit=='T' and manual:
            value = manual()
            if not value:
                raise Cancel
            return list(dict.fromkeys([rows[i][0] for i in sorted(marked)]+[value])) if many else value
        elif hit=='G' and current is not None:
            notice('Current grants',current)
        elif hit in ('ENTER','') and many and marked:
            return [rows[i][0] for i in sorted(marked)]
        elif hit in ('ENTER','') and many and explicit:
            notice('Nothing selected','Space marks an item. A marks all matching items. B cancels.')
        elif visible:
            i = visible[pos]
            r = rows[i]
            if hit in ('ENTER',''):
                return [r[0]] if many else r[0]
            if hit in (' ','SPACE') and many:
                explicit = True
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
    def typed():
        return app.ask('Database name (existing or future, blank cancels)').strip()
    items = list(dict.fromkeys(([default] if default else [])+sorted(optional(session.databases) or [])))
    rows = [(v,v,'Database','Select this database') for v in items]
    rows.insert(1 if items else 0,('','Enter a name','New or hidden','Assign access before the database exists. This does not create it.'))
    value = choose(app,label+' | T enter any name',rows,manual=typed) or typed()
    if not value:
        raise Cancel
    return value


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


ACTIONS.update({
    'addShard':'Attach a new shard to a sharded cluster.',
    'allCollectionStats':'Collect statistics for multiple collections.',
    'analyze':'Analyze collection data to generate query optimizer statistics.',
    'analyzeShardKey':'Evaluate shard key distribution and read/write patterns.',
    'anyAction':'Matches every privilege action on the given resource. Extremely broad.',
    'appendOplogNote':'Write a marker entry into the replication operation log.',
    'applicationMessage':'Write application messages to the server log.',
    'applyOps':'Apply replication operations directly. Internal maintenance only.',
    'auditConfigure':'Change audit configuration or filters.',
    'authSchemaUpgrade':'Upgrade stored authentication metadata.',
    'blockReplicaSetWrites':'Block replica set writes during maintenance.',
    'bypassDefaultMaxTimeMS':'Run operations beyond the default time limit.',
    'bypassReplicaSetWritesBlocking':'Allow writes while replica set writes are blocked.',
    'bypassWriteBlockingMode':'Write despite cluster-wide user write blocking.',
    'checkMetadataConsistency':'Check sharding metadata for inconsistencies.',
    'cleanupOrphaned':'Clean up orphaned documents on a shard.',
    'cleanupStructuredEncryptionData':'Clean up queryable encryption metadata.',
    'clearJumboFlag':'Allow a large chunk to be considered for migration again.',
    'compact':'Reclaim unused storage space for a collection.',
    'compactStructuredEncryptionData':'Compact queryable encryption metadata.',
    'configureQueryAnalyzer':'Configure sampling for query analysis.',
    'connPoolStats':'Inspect outbound database connection pool statistics.',
    'connPoolSync':'Flush cached outbound database connections.',
    'createSearchIndexes':'Create search indexes on a collection.',
    'dbCheck':'Run a replica set data consistency check.',
    'dbHash':'Calculate collection hashes to compare database contents.',
    'dropConnections':'Close outgoing connections to specified hosts.',
    'dropSearchIndex':'Remove a search index.',
    'listSearchIndexes':'Inspect search index definitions and status.',
    'updateSearchIndex':'Modify a search index definition.',
    'moveChunk':'Move a chunk between shards.',
    'splitChunk':'Split a sharded collection chunk.',
    'removeShard':'Remove a shard and drain its data.',
    'replSetReconfig':'Change replica set membership or configuration.',
    'replSetStateChange':'Change the operational state of replica set members.',
    'replSetGetConfig':'Inspect the replica set configuration.',
    'getDefaultRWConcern':'Inspect default read and write concerns.',
    'setDefaultRWConcern':'Set default read and write concerns.',
    'logRotate':'Rotate the server log files.',
    'listShards':'Inspect the cluster shard inventory.',
    'getShardMap':'Inspect the mapping between shard names and hosts.',
    'top':'Inspect operation time and counts per collection.',
    'hostInfo':'Inspect server hardware and operating system information.',
    'internal':'Perform internal server operations. Never assign to an application.'
})
CLUSTER.update('addShard appendOplogNote applicationMessage auditConfigure authSchemaUpgrade blockReplicaSetWrites bypassDefaultMaxTimeMS bypassReplicaSetWritesBlocking bypassWriteBlockingMode connPoolStats connPoolSync dropConnections removeShard replSetReconfig replSetStateChange replSetGetConfig getDefaultRWConcern setDefaultRWConcern logRotate listShards getShardMap top hostInfo'.split())
COLLECTION.update('compact analyze analyzeShardKey createSearchIndexes dropSearchIndex listSearchIndexes updateSearchIndex'.split())
INTERNAL = {'anyAction','internal','applyOps','authSchemaUpgrade'}


def describe(action):
    return ACTIONS.get(action,'Server-specific action. Check the resource and granting roles in Details before assigning.')


def mongo_roles(session,db):
    result = optional(lambda:session.db[db].command({'rolesInfo':1,'showBuiltinRoles':True,'showPrivileges':True}))
    if result and result.get('roles'):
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
    raise ValueError('Expected a custom role.')


def mongo_user(app,c,session):
    result = optional(lambda:session.db.admin.command({'usersInfo':{'forAllDBs':True},'showCredentials':False}))
    users = {(u['user'],u['db']):', '.join(v['role']+'@'+v['db'] for v in u['roles'])
             for u in (result or {}).get('users',[])}
    if c.get('user'):
        users.setdefault((c['user'],c['auth']),'Connected account')
    def manual():
        return app.ask('Username').strip(),app.ask('Authentication database',default=c['auth']).strip()
    target,db = choose(app,'User | Scope identifies the login database, not the grant destination',
                       [(key,key[0],key[1],desc or 'No direct roles') for key,desc in sorted(users.items())],manual=manual)
    if not target or not db:
        raise Cancel
    return target,db


def destination_name(app,session,default=None):
    action = choose(app,'Database scope',[
        ('new','Type database name','New or existing','Grants do not create the database.'),
        ('list','Browse databases','Existing','Select from names visible to this account.')])
    if action=='list':
        return database(app,session,default)
    name = app.ask('Database name (blank cancels)').strip()
    if not name:
        raise Cancel
    if not re.fullmatch('[a-zA-Z0-9_-]{1,63}',name):
        raise ValueError('Use letters, digits, underscores or hyphens for a new name.')
    return name


def role_source(app,session,default):
    if choose(app,'Where does the role apply?',[
            ('db','Database roles','New or existing','Choose readWrite or another database role.'),
            ('server','Server roles','admin','Cluster, backup, all-database and administrator roles.')])=='server':
        return 'admin'
    return destination_name(app,session,default)


def mongo_change(app,c,session,action,default):
    grant = action.startswith('Grant')
    membership = action.endswith('role') or action=='Inspect grants'
    role = not membership or choose(app,'Choose a user or a custom role',[
        ('user','User','Account','Assign membership directly to an account.'),
        ('role','Role','Group','A custom role can inherit other roles.')])=='role'
    if role:
        db = database(app,session,default,'Database that owns the custom role')
        target = mongo_target(app,c,session,db,role)
    else:
        target,db = mongo_user(app,c,session)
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
            source = role_source(app,session,default) if not role or db=='admin' else db
            rows = role_rows(mongo_roles(session,source),assigned)
            rows = [r for r in rows if r[1]!='__system' and (not role or r[0]!=(target,db))]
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
    privilege = mongo_privilege(app,session,db,target,info,grant,current)
    return db,{'grantPrivilegesToRole' if grant else 'revokePrivilegesFromRole':target,'privileges':[privilege]}


def mongo_privilege(app,session,db,target,info,grant,current,*,preset=None):
    scopes = [('DATABASE','One new or existing database'),('COLLECTION','One named collection')]
    if db=='admin':
        scopes.append(('ALL','All ordinary databases and collections'))
        if not preset:
            scopes.append(('CLUSTER','Server-wide administration'))
    scope = choose(app,'Privilege scope for '+target,[(v,v,'Resource',label) for v,label in scopes])
    if scope=='CLUSTER':
        resource = {'cluster':True}
    else:
        name = '' if scope=='ALL' else destination_name(app,session) if db=='admin' else db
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
    allowed = allowed-INTERNAL
    options = allowed-existing if grant else existing if info else allowed
    if preset and not set(preset)<=options:
        raise ValueError('Selected actions span incompatible resources. Use A > Bulk to combine different scopes.')
    picks = preset or choose(app,('Grant' if grant else 'Revoke')+' | '+target,[(a,a,scope,describe(a)) for a in sorted(options)],many=True,current=current,
                   manual=lambda:app.ask('MongoDB action'))
    if grant and INTERNAL.intersection(picks):
        raise ValueError('Internal actions are not available for application grants.')
    if not all(re.fullmatch('[A-Za-z][A-Za-z0-9]*',a) for a in picks):
        raise ValueError('Invalid action name.')
    return dict(resource=resource,actions=picks)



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
    catalog.pop('ALL PRIVILEGES',None)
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


def sql_change(app,c,session,action,default,*,selected=None,preset=None):
    from db_access import account
    maria = c.get('server')=='mariadb'
    accounts = sql_accounts(session,maria) if not selected or action.endswith('role') else []
    def manual():
        if maria and app.ask('MariaDB role instead of login account? [y/N]').lower()=='y':
            return core.ident(app.ask('Role name'))
        return account(app,'Account name')
    target = selected or choose(app,'Target account or role | T if account listing is restricted',accounts,manual=manual)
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
            elif not maria and grant and description!='Granted as role':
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
            picked = choose(app,'Known roles | T for another role | '+target,roles,current=existing,manual=role_name,many=action!='Set default roles')
            values = picked if isinstance(picked,list) else [picked]
            from db_client import notice
            notice('Review role grants','\n\n'.join(v+'\n'+grants(session,v) for v in values))
            body = ', '.join(values)
            if app.ask('Use these roles? [y/N]').lower()=='y':
                break
        if action=='Set default roles':
            return 'SET DEFAULT ROLE '+body+(' FOR ' if maria else ' TO ')+target
        extra = ' WITH ADMIN OPTION' if grant and app.ask('Allow role delegation? [y/N]').lower()=='y' else ''
        if maria and len(values)>1:
            return target,[('GRANT '+v+' TO ' if grant else 'REVOKE '+v+' FROM ')+target+extra for v in values]
    else:
        scope = choose(app,'Privilege scope | '+target,[(k,k,'Scope',desc) for k,desc in [
            ('DATABASE','One existing or future database'),('TABLE','One table or view'),('COLUMN','One table column'),
            ('FUNCTION','One stored function'),('PROCEDURE','One stored procedure'),('GLOBAL','Entire server, including future databases')]],current=existing)
        resource = '*.*'
        if scope!='GLOBAL':
            db = destination_name(app,session,default) if scope=='DATABASE' else database(app,session,default)
            if scope=='DATABASE':
                if '%' in db or chr(92) in db:
                    raise ValueError('Database grant patterns need manual review in the SQL editor.')
                if '_' in db:
                    settings = [] if maria else query(session,"SHOW VARIABLES LIKE 'partial_revokes'")
                    if not settings or str(settings[0][1]).upper() not in ('ON','1'):
                        db = db.replace('_',chr(92)+'_')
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
        options = privilege_rows(session,scope)
        if preset and not set(preset)<={r[0] for r in options}:
            raise ValueError('Some selected privileges are unavailable at this scope. Choose a compatible scope.')
        privileges = preset or choose(app,action+' on '+resource+' | '+target,options,many=True,current=existing)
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
        kind = choose(app,'Access catalog',[
            ('roles','Roles','Database','Browse built-in roles, custom roles and their privileges.'),
            ('actions','Privilege actions','Reference','Inspect action names and descriptions.')])
        db = 'admin' if kind=='actions' else role_source(app,session,default)
        roles = mongo_roles(session,db)
        sources = {a:set() for a in ACTIONS}
        scopes = {}

        for r in roles:
            for p in r.get('inheritedPrivileges',r.get('privileges',[])):
                for a in p['actions']:
                    sources.setdefault(a,set()).add(r['role'])
                    res = p.get('resource',{})
                    scope = 'Cluster' if res.get('cluster') else 'Any resource' if res.get('anyResource') else 'Collection' if res.get('collection') else 'Database'
                    scopes.setdefault(a,set()).add(scope)
        rows = role_rows([r for r in roles if r['role']!='__system']) if kind=='roles' else [
            (a,a,', '.join(sorted(scopes.get(a,()))) or ('Cluster' if a in CLUSTER else 'Collection' if a in COLLECTION else 'Reference'),describe(a),
             'Reported by roles: '+', '.join(sorted(owners)) if owners else 'Reference only for this database.')
            for a,owners in sorted(sources.items()) if a not in INTERNAL]
    picks = choose(app,'Access catalog | D details, Enter prepare grant',rows,many=True)
    if not sql and kind=='actions' and INTERNAL.intersection(picks):
        raise ValueError('Internal actions cannot be assigned here. For administrative access choose U > A > Super administrator.')
    if not sql and kind=='roles' and any(r=='__system' for r,d in picks):
        raise ValueError('The internal __system role cannot be assigned here.')
    target,commands = admin_plan(app,c,session,'catalog',catalog_kind=kind,preset=picks)
    apply_batch(app,c,session,target,commands,'bulk')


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


def admin_plan(app,c,session,mode,*,catalog_kind=None,preset=None):
    """Build a reviewed user grant. Do not execute any changes here."""
    sql = c['engine']=='mysql'
    if sql:
        maria = c.get('server')=='mariadb'
        accounts = sql_accounts(session,maria)
        users = [r for r in accounts if not maria or r[2]!='Role']
        from db_access import account
        target = choose(app,'Select existing grantee | Verify the host',users,
                      manual=lambda:account(app,'Existing account name'))
        # Verify an exact existing grantee before attempting any broad grants.
        query(session,'SHOW GRANTS FOR '+target)
        if mode=='catalog':
            return target,[(None,sql_change(app,c,session,'Grant privileges',None,selected=target,preset=preset))]
        if mode=='super':
            return target,[(None,'GRANT ALL PRIVILEGES ON *.* TO '+target+' WITH GRANT OPTION')]
        if mode=='all':
            known = [v for v,_,_,desc in accounts if v!=target and desc in ('MariaDB role','Granted as role')]
            if not known:
                raise ValueError('No confirmed roles visible. Use Manage > Grant role for an unassigned role.')
            if maria:
                return target,[(None,'GRANT '+v+' TO '+target) for v in known]
            return target,[(None,'GRANT '+', '.join(known)+' TO '+target)]
        commands = []
        while True:
            kind = choose(app,'Add to '+target,[
                ('Grant privileges','Privileges','Select scope','Choose multiple permissions at this scope.'),
                ('Grant role','Roles','Server','Assign one or more roles to this account.')])
            statement = sql_change(app,c,session,kind,None,selected=target)
            statements = statement[1] if isinstance(statement,tuple) else [statement]
            commands.extend((None,q) for q in statements)
            if app.ask('Add more roles or privileges for this user? [y/N]').lower()!='y':
                return target,list(dict.fromkeys(commands))

    user,auth = mongo_user(app,c,session)
    target = user+'@'+auth
    record = session.db[auth].command({'usersInfo':user})['users']
    if not record:
        raise ValueError('Choose an existing user.')
    assigned = {(r['role'],r['db']) for r in record[0]['roles']}
    commands = []
    selected = []
    if mode=='super':
        selected = [('root','admin')]
    elif mode=='all':
        source = role_source(app,session,None)
        roles = mongo_roles(session,source)
        if any(r.get('offline') for r in roles):
            raise ValueError('Cannot verify the role list. Inspect roles with an authorized account.')
        selected = [(r['role'],source) for r in roles if r['role']!='__system']
    elif catalog_kind=='roles':
        selected = preset
    else:
        privileges = []
        if catalog_kind=='actions':
            cluster = set(CLUSTER)
            for role in mongo_roles(session,'admin'):
                for priv in role.get('privileges',[]):
                    if priv['resource'].get('cluster'):
                        cluster.update(priv['actions'])
            server = [a for a in preset if a in cluster]
            scoped = [a for a in preset if a not in cluster]
            if server:
                privileges.append(dict(resource={'cluster':True},actions=server))
            if scoped:
                privileges.append(mongo_privilege(app,session,'admin',target,{},True,'New custom role',preset=scoped))
        while not catalog_kind:
            choice = choose(app,'Bulk assignment | '+target,[
                ('role','Select roles','Any scope','Assign one or more existing roles.'),
                ('action','Select actions','Custom role','Bundle privileges in a new role and assign it to this user.')])
            if choice=='role':
                source = role_source(app,session,None)
                rows = role_rows(mongo_roles(session,source),assigned|set(selected))
                selected.extend(choose(app,'Roles on '+source,[r for r in rows if r[1]!='__system'],many=True))
            else:
                item = mongo_privilege(app,session,'admin',target,{},True,json.dumps(privileges,indent=2))
                same = next((p for p in privileges if p['resource']==item['resource']),None)
                if same:
                    same['actions'] = sorted(set(same['actions']+item['actions']))
                else:
                    privileges.append(item)
            if app.ask('Add more roles or privileges for this user? [y/N]').lower()!='y':
                break
        if privileges:
            role = app.ask('New custom role name in admin (existing roles are never overwritten)').strip()
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,62}',role):
                raise ValueError('Enter a new role name starting with a letter.')
            commands.append(('admin',dict(createRole=role,privileges=privileges,roles=[])))
            selected.append((role,'admin'))
    additions = [dict(role=r,db=d) for r,d in dict.fromkeys(selected) if (r,d) not in assigned]
    if not additions:
        raise ValueError('No additional roles to grant.')
    commands.append((auth,dict(grantRolesToUser=user,roles=additions)))
    return target,commands


def apply_batch(app,c,session,target,commands,mode):
    from db_client import notice,receipt,safe
    from db_tools import before_change
    sql = c['engine']=='mysql'
    warning = 'Review each command. A later failure can leave earlier changes applied.'
    if not sql and any(r['role']=='root' and r['db']=='admin' for r in commands[-1][1].get('roles',[])):
        mode = 'super'
    if mode=='super':
        warning += (' Global privileges with delegation. Proxy rights and future dynamic privileges may require separate grants.'
                    if sql else ' MongoDB root grants broad server administration and data access.')
    if mode=='all':
        warning += (' All confirmed visible roles only. MySQL accounts without known memberships are excluded. Activation may be required.'
                    if sql else ' Includes powerful administrative roles if present. Internal __system is excluded.')
    lines = [safe(c['host'])+' '+str(c['port'])+' | '+safe(target),warning]
    for index,(db,cmd) in enumerate(commands,1):
        lines.append(str(index)+'. '+(cmd if sql else db+'\n'+json.dumps(cmd,indent=2,ensure_ascii=False)))
    notice('Review access changes | Q to decide','\n\n'.join(lines))
    token = ('ADMIN ' if mode=='super' else 'APPLY ')+target
    if app.ask('Type '+safe(token)+' to approve these grants')!=token:
        return
    if not sql and not before_change(app,c):
        return
    completed = 0
    try:
        for db,cmd in commands:
            if sql:
                with closing(session.db.cursor()) as cur:
                    cur.execute(cmd)
            else:
                session.db[db].command(cmd)
            completed += 1
    except Exception:
        receipt(app,'bulk-access',False)
        notice('Access changes stopped',str(completed)+' commands completed. Inspect current grants before retrying.')
        raise
    receipt(app,'bulk-access',True)
    if sql:
        details = grants(session,target)
    else:
        db,cmd = commands[-1]
        record = session.db[db].command({'usersInfo':cmd['grantRolesToUser']})['users']
        details = json.dumps(record[0]['roles'],indent=2) if record else 'User unavailable. Inspect grants.'
        if not record or not all(role in record[0]['roles'] for role in cmd['roles']):
            notice('Grant verification incomplete','Check current grants before retrying.\n'+details)
            return
    notice('Access commands completed | '+safe(target),details)


def bulk(app,c,session):
    mode = choose(app,'Assign access to one user',[
        ('bulk','Bulk roles / privileges','Selected scopes','Choose multiple grants and review them together.'),
        ('all','Grant all roles','Visible roles','Grant confirmed roles. Review all role names before applying.'),
        ('super','Super admin / all privileges','Server-wide','Grant MongoDB root.' if c['engine']=='mongodb'
         else 'Grant ALL PRIVILEGES on *.* with GRANT OPTION.')])
    target,commands = admin_plan(app,c,session,mode)
    apply_batch(app,c,session,target,commands,mode)
