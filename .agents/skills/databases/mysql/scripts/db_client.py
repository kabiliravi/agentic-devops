# SPDX-License-Identifier: GPL-3.0-only
"""Shared database navigator and query editor for local and SSH launchers."""
from dataclasses import replace
from contextlib import closing,contextmanager
import json
import re
import os
import sys
import subprocess
import uuid

from runtime import ui, Jump
from skill_vault import Vault, expiration
import text_editor
import db_core as core
import db_files as files
import db_workbench as work
import db_inline
import run_history

from db_tools import before_change


def safe(value):
    if isinstance(value,(bytes,bytearray)):
        return f'<{len(value)} bytes>'
    return ''.join(c if ui.printable(c) else ' ' for c in str(value))


def notice(title,detail,*,diagnosis=None):
    if not diagnosis:
        return ui.show_help(title,str(detail))
    slug,evidence = diagnosis
    def ask(cursor):
        import skill_ai
        skill_ai.help_session(slug,evidence='Explain this database issue and suggest safe verification steps. '
                              'Use the least privileges needed. Do not execute changes.\n'+evidence)
    ui.show_help(title,str(detail),assistant=ask)


def problem(app,title,detail,operation,exc):
    # Send only fixed operation labels and numeric codes. No raw driver errors or user data.
    code = getattr(exc,'code',None) or getattr(exc,'errno',None)
    evidence = str(app.slug)+' | '+operation
    if isinstance(code,int):
        evidence += ' | error '+str(code)
    notice(title,detail,diagnosis=(app.slug,evidence))


def permission_denied(app,exc,operation,target):
    hint = 'Press I for current roles. From the MongoDB main menu use U then R to check restore access or U then M to manage roles.'
    if isinstance(exc,files.RestoreDenied):
        operation = 'restore-'+exc.operation
        target = exc.database
        app.restore_destination = target
        if exc.operation in ('listCollections','listDatabases'):
            hint += (' The destination check failed before any writes. Verify '+exc.operation+
                     ' access. For a normal JSON restore, request readWrite on the destination database. '
                     'User administration alone does not grant data access.')
        elif exc.operation=='dropDatabase':
            hint += ' Replacement requires dropDatabase. Choose merge if deletion is unnecessary.'
        else:
            hint += ' Check readWrite on the destination. Inspect for partial changes before retrying.'
    context = ('The built-in Python client uses PyMongo to restore a JSON folder (T then F). '
               'This is the actual server denial on the connected account. '
               'Use the standalone MongoDB skill main menu U then R for scoped restore grants and verification. No browser needed. ' if isinstance(exc,files.RestoreDenied) else '')
    receipt(app,operation.lower()+'-denied-13',False)
    notice('13 | Permission denied',operation+' on '+safe(target)+'. '+hint+
           ' Session remains open. A asks AI about this failure.',
           diagnosis=(app.slug,context+'MongoDB authorization error 13 during '+operation+'. '+hint))


def receipt(app,action,ok):
    try:
        run_history.record(app,action,[('result','passed' if ok else 'failed')])
    except OSError:
        print('Could not save the local receipt.')


def failure(exc):
    if type(exc).__name__ in ('ServerSelectionTimeoutError','ConnectionFailure','NetworkTimeout'):
        reason = str(exc).lower()
        if 'certificate' in reason or 'ssl' in reason or 'tls' in reason:
            return 'MongoDB TLS failed. Verify the server certificate, hostname, CA and TLS configuration.'
        return 'MongoDB unreachable. Check DNS, port and listener. For a loopback-only VM use SSH then B and 127.0.0.1.'
    if isinstance(exc,json.JSONDecodeError):
        return f'Invalid JSON at line {exc.lineno}, column {exc.colno}. Use double-quoted keys and separate command objects with semicolons.'
    if isinstance(exc,ImportError):
        return 'Choose D to install client drivers on this target, then reconnect.'
    if type(exc) in (ValueError,FileNotFoundError):
        return safe(exc)
    code = getattr(exc,'errno',None) or getattr(exc,'code',None)
    hints = {2055:'Connection lost. T tests the MySQL greeting. Check the listener, network and TLS settings.',
             2026:'MySQL TLS failed. Verify the hostname and issuing CA.',
             1130:'MySQL rejected the client host. Check the account host with the database administrator.',
             1045:'Login rejected. K changes the username or password.',1049:'Unknown database. Refresh the list.',
             11000:'Duplicate document key.',51003:'Account already exists. Use U to review it.',
             1062:'Duplicate key. Review unique columns.',1451:'Related rows prevent deletion.',
             1452:'Check the referenced parent key.',1364:'Supply all required columns.',
             1064:'SQL syntax error. Check statement delimiters and server version.',
             1142:'Missing permission for this operation.',2003:'Connection failed. Check the port and listener.',
             18:'Login rejected. admin is the usual authentication database. Use the actual MongoDB username. K > E edits a saved login. On the server M > T tests anonymous access and M > A checks account setup.',
             13:'Operation is not authorized for this account.'}
    if code in hints:
        return str(code)+' | '+hints[code]
    if isinstance(exc,subprocess.CalledProcessError):
        return 'Tool failed with exit '+str(exc.returncode)+'. Review prerequisites, permissions and partial changes before retrying.'
    return f'{type(exc).__name__} {code or ""}. Check the endpoint, TLS, credentials, statement and permissions. Inspect server state before retrying.'


def key_frame(title,lines,status,hints,pos,count):
    width,_ = ui.size()
    body = []
    for i,line in enumerate(lines):
        value = safe(line)
        row = value[:width].ljust(width)
        body.append(ui.paint(row,'30;106') if value.startswith('> ') else
                    ui.paint(row,'97;44') if i==0 and 'Page ' in status else row)
    frame = ui.frame_rows(safe(title),body,safe(status),hints,pos,max(1,count))
    if ui.VT:
        print(''.join(f'\033[{i};1H{line}\033[K' for i,line in enumerate(frame,1)),end='',flush=True)
    else:
        print(*frame,sep='\n')
    hit = ui.key().upper()
    if hit=='?':
        notice(title,'\n'.join(hints)+'\nArrows move. PgUp and PgDn change pages. Esc goes back.')
    if hit in ('/','F','S','K','T'):
        print()
    return hit


@ui.screen()
def pick(app,title,items,actions=None,empty='No matches'):
    actions = actions or {}
    query = ''
    pos = 0
    while True:
        names = [n for n in items if query.casefold() in str(n).casefold()]
        height = max(1,ui.size()[1])
        start = pos//height*height
        lines = [('> ' if pos==i else '  ')+safe(n) for i,n in enumerate(names[start:start+height],start)]
        hit = key_frame(title,lines or ['No matches' if query else empty],f'{len(names)} items | ? All shortcuts | Filter {query}',
                        ['Enter Open','/ Find','B Back']+[k+' '+v for k,v in actions.items()],pos,len(names))
        if hit in ('B','BACK','ESC','Q','X'):
            return None,None
        if hit in actions:
            return hit,names[pos] if names else None
        if hit=='/':
            query,pos = app.ask('Partial name (blank clears)'),0
        elif hit in ('ENTER','') and names:
            return 'ENTER',names[pos]
        elif names:
            pos = ui.move(hit,pos,height,len(names))


def refine(app,view):
    mode = app.ask('Combine conditions with AND or OR',default=view.mode).upper()
    tests = []
    while True:
        _,field = pick(app,'Filter column | B finishes',view.fields)
        if field is None:
            break
        op = app.ask('Operator = != > >= < <= contains null exists',default='=')
        value = None
        if op not in ('null','exists'):
            value = app.ask('Value | text by default, prefix number with # or type true/false')
            if value.startswith('#') and re.fullmatch(r'-?\d+(?:\.\d+)?',value[1:]):
                value = json.loads(value[1:])
            elif value in ('true','false'):
                value = value=='true'
        tests.append((field,op,value))
        if app.ask('Add another condition? [y/N]').lower()!='y':
            break
    return replace(view,mode=mode,conditions=tuple(tests))


@ui.screen()
def grid(app,title,load,view=None,edit=None,metadata=None,exchange=None,record=None):
    offset = pos = left = 0
    while True:
        width,height = ui.size()
        size = max(1,height-1)
        rows = load(view,offset,size)
        more,rows = len(rows)>size,rows[:size]
        cols = list(dict.fromkeys(k for row in rows for k in row)) or list(view.fields if view else ())
        pos = min(pos,max(0,len(rows)-1))
        while True:
            wid = max(1,min(30,(width-3)//max(1,min(len(cols),max(1,width//18)))-3))
            count = max(1,(width-2)//(wid+3))
            left = min(left,max(0,len(cols)-1))
            visible = cols[left:left+count]
            def line(values):
                cells = [safe(v) for v in values]
                return ' | '.join((v[:wid-1]+'?' if len(v)>wid else v).ljust(wid) for v in cells)
            body = ['  '+line(visible)] + [
                ('> ' if i==pos else '  ')+line(row.get(k,'') if row.get(k,'') is not None else 'NULL' for k in visible)
                for i,row in enumerate(map(db_inline.masked,rows))]
            status = f'Page {offset//size+1} | {len(rows)} rows | {len(cols)} columns | Left/Right | ? Help'
            hints = ['Enter Edit JSON' if record else 'Enter Detail','PgUp/PgDn','B Back']
            if view:
                status += f' | {len(view.conditions)} {view.mode} | Search {view.search} | Sort {view.sort}'
                hints.extend(['/ Search','F Filter','S Sort','C Clear','E Editor','M Metadata','R Reload'])
            if exchange:
                hints.insert(1,'J JSON files')
            if record:
                hints[1:1] = ['I Insert','U Update','D Delete','G Builder','A AI query']
            hit = key_frame(title,body if rows else ['No matching rows'],status,hints,pos,len(rows))
            if hit in ('B','ESC','BACK','Q','X'):
                return False
            if record and hit in ('ENTER','') and rows:
                hit = 'DETAIL'
            if hit in ('ENTER','') and rows:
                notice(title,json.dumps(db_inline.masked(rows[pos]),default=str,indent=2,ensure_ascii=False))
            elif hit in ('LEFT','RIGHT'):
                left = max(0,left+(1 if hit=='RIGHT' else -1))
            elif hit=='PGDN' and more:
                offset,pos = offset+size,0
                break
            elif hit=='PGDN' and not view:
                return True
            elif hit=='PGUP':
                offset,pos = max(0,offset-size),0
                break
            elif hit in ('UP','DOWN','HOME','END') and rows:
                pos = ui.move(hit,pos,size,len(rows))
            elif record and hit in ('I','U','D','G','A','DETAIL'):
                try:
                    if record(hit,rows[pos] if rows else None,view,rows,pos):
                        if hit=='D' and len(rows)==1:
                            offset = max(0,offset-size)
                        if hit=='I':
                            offset = 0
                        break
                except Jump:
                    raise
                except Exception as exc:
                    problem(app,'Grid action stopped',failure(exc),'grid-action',exc)
            elif exchange and hit=='J':
                try:
                    view = exchange(view)
                except Jump:
                    raise
                except Exception as exc:
                    problem(app,'JSON operation stopped',failure(exc),'json-operation',exc)
                    continue
                offset = pos = left = 0
                break
            elif view and hit in ('S','C','F','/','R','M','E'):
                try:
                    if hit=='S':
                        _,field = pick(app,'Sort column',view.fields)
                        if field is None:
                            continue
                        direction = app.ask('ASC or DESC',default='ASC').upper()
                        view = replace(view,sort=tuple(pair for pair in view.sort if pair[0]!=field)+((field,direction),))
                    if hit=='F':
                        view = refine(app,view)
                    if hit=='/':
                        view = replace(view,search=app.ask('Literal substring across columns (blank clears)'))
                    if hit=='C':
                        view = core.View(view.fields)
                    if hit=='M':
                        metadata()
                    if hit=='E':
                        edit()
                except ValueError as exc:
                    notice('Invalid filter',exc)
                    continue
                offset = pos = left = 0
                break


def results(app,title,rows):
    if not rows:
        notice(title,'No rows returned.')
        return True
    return grid(app,title+' | PgDn advances, B closes result',lambda _,offset,size:rows[offset:offset+size+1])


def exchange_json(app,session,name,obj,view,c=None):
    options = ['Save filter','Load filter','Export all matching documents','Import documents by _id']
    sql = isinstance(session,core.MySQL)
    if sql:
        options[2:] = ['Export all matching rows','Import rows by primary key']
    _,choice = pick(app,('MySQL' if sql else 'MongoDB')+' JSON | '+name+'/'+obj,options)
    if not choice:
        return view
    path = files.choose(app,pick,'.json',choice in (options[0],options[2]))
    if not path:
        return view
    if choice==options[0]:
        files.save(path,[files.preset(view)])
    elif choice==options[1]:
        return files.restore(files.read(path),view.fields)
    elif sql and choice==options[2]:
        files.save(path,files.sql_documents(session,name,obj,view))
    elif sql:
        docs = json.loads(files.read(path))
        if isinstance(docs,dict):
            docs = [docs]
        if not isinstance(docs,list):
            raise ValueError('Choose a JSON array of rows.')
        print(safe(path),'->',safe(name),safe(obj),len(docs),'rows. Grid filters ignored. Nontransactional writes may persist.')
        if app.ask('Update matching primary keys and insert new rows? [y/N]').lower()=='y':
            summary = files.sql_import(session,name,obj,docs)
            receipt(app,'row-import',True)
            notice('Import complete',summary)
        return view
    elif choice==options[2]:
        with closing(session.cursor(name,obj,view)) as cursor:
            files.save(path,files.documents(cursor))
    else:
        from bson import json_util
        docs = files.validate(json_util.loads(files.read(path)))
        print(safe(path), '->',safe(name),safe(obj),len(docs),'documents, ignoring grid filters.')
        print('Update supplied fields by _id or insert. Earlier writes can survive an error.')
        if app.ask('Import documents? [y/N]').lower()!='y':
            return view
        if not before_change(app,c):
            return view
        try:
            summary = files.apply_documents(session.db[name][obj],docs)
        except Exception:
            receipt(app,'document-import',False)
            notice('Import stopped','Check for partial writes before retrying.')
            raise
        receipt(app,'document-import',True)
        notice('Import complete',summary)
        return replace(view,fields=tuple(dict.fromkeys((*view.fields,*session.fields(name,obj)))))
    notice('Saved',safe(path))
    return view


def endpoint(c):
    return c['host'] if c['host'].startswith('mongodb+srv://') else f"{c['host']}:{c['port']}"


@contextmanager
def closing_session(c,password):
    session = core.connect(c,password)
    with closing(session.db):
        yield session


def editor(app,c,password,name,obj=None,initial=None):
    sql = c['engine']=='mysql'
    source = initial if initial is not None else (
        ('SELECT * FROM '+core.ident(obj)+' LIMIT 100;' if obj else 'SHOW DATABASES;') if sql else
        json.dumps({'find':obj,'filter':{},'limit':100} if obj else {'ping':1},indent=2,ensure_ascii=False)+';')
    label = f"{c['user']}@{endpoint(c)}/{name or '(server)'}"
    previous = None
    while True:
        buf = text_editor.Buffer(source,100000)
        action = text_editor.code_view('Ctrl+S for RUN, G builder, A AI'+(' or files' if sql else '')+' | Ctrl+X back | '+label,
                                       'query.sql' if sql else 'command.json',buf,editable=True,new_file=True)
        if action!='SAVE':
            return
        source = buf.text
        print(label,'| Trusted commands only. Writes can commit immediately. Earlier commands may survive failure.')
        choice = app.ask('G builder | A AI query | '+('S save | L load | ' if sql else '')+
                         ('P previous draft | ' if previous is not None else '')+
                         'RUN execute | Enter edit').upper()
        if choice=='P' and previous is not None:
            (source,name),previous = previous,(source,name)
            label = f"{c['user']}@{endpoint(c)}/{name or '(server)'}"
            continue
        if choice in ('G','A'):
            try:
                with closing_session(c,password) as session:
                    selected = name
                    if not selected:
                        _,selected = pick(app,'Choose database',session.databases())
                    if not selected:
                        continue
                    proposal = work.draft(app,c,session,selected,obj,None,choice)
                if proposal:
                    previous,source = (source,name),proposal
                    name = selected
                    label = f"{c['user']}@{endpoint(c)}/{name}"
            except Jump:
                raise
            except Exception as exc:
                problem(app,'Draft stopped',failure(exc),'draft',exc)
            continue
        if not source.strip() and choice!='L':
            continue
        if sql and choice.upper() in ('S','L'):
            try:
                saving = choice.upper()=='S'
                path = files.choose(app,pick,'.sql',saving)
                if path and saving:
                    files.save(path,[source])
                    notice('Saved',safe(path))
                elif path:
                    previous = source,name
                    source = files.read(path,100000)
            except (ValueError,OSError) as exc:
                problem(app,'SQL file stopped',failure(exc),'sql-file',exc)
            continue
        if choice.upper()!='RUN':
            continue
        try:
            if not sql:
                routine = {'find','count','distinct','listCollections','listDatabases','listIndexes','ping',
                           'serverStatus','connectionStatus','usersInfo','rolesInfo','dbStats','collStats','buildInfo',
                           'create','createIndexes','createUser','createRole','grantRolesToUser','grantRolesToRole',
                           'grantPrivilegesToRole','insert','explain','hello','getMore'}
                if any(next(iter(cmd)) not in routine for cmd in core.mongo_batch(source)) and not before_change(app,c):
                    continue
            session = core.connect(c,password)
            with closing(session.db):
                session.run(name,source,lambda rows:results(app,label,rows))
            receipt(app,'database-command',True)
        except Exception as exc:
            if isinstance(exc,Jump):
                raise
            receipt(app,'database-command',False)
            problem(app,'Batch stopped',failure(exc)+(' Check I for roles on '+safe(name or 'admin')+'.' if getattr(exc,'code',None)==13 else ''),'command-batch',exc)
        if app.ask('Edit this batch again? [y/N]').lower()!='y':
            return


def administer(app,c,password,name,obj):
    sql = c['engine']=='mysql'
    templates = {
        'Server version':'SELECT VERSION();','Connections':'SHOW PROCESSLIST;',
        'Server status':'SHOW GLOBAL STATUS;','Server settings':'SHOW VARIABLES;',
        'Users':'SELECT User,Host FROM mysql.user;', 'My grants':'SHOW GRANTS;',
        'Roles and accounts':'SELECT User, Host, account_locked FROM mysql.user;',
        'Create role':"CREATE ROLE 'review_role';",
        'Grant read access':"GRANT SELECT ON "+core.ident(name or 'database_name')+".* TO 'review_role';",
        'Revoke read access':"REVOKE SELECT ON "+core.ident(name or 'database_name')+".* FROM 'review_role';",
        'Engine status':'SHOW ENGINE INNODB STATUS;', 'Replication status':'SHOW REPLICA STATUS;',
        'Binary logs':'SHOW BINARY LOGS;', 'Open tables':'SHOW OPEN TABLES;',
        'Active transactions':'SELECT * FROM information_schema.INNODB_TRX;',
        'Database privileges':'SELECT * FROM information_schema.SCHEMA_PRIVILEGES;',
        'Create database':'CREATE DATABASE '+core.ident('new_database')+';',
        'Storage by database':'SELECT TABLE_SCHEMA, SUM(DATA_LENGTH+INDEX_LENGTH) FROM information_schema.TABLES GROUP BY TABLE_SCHEMA;'
    } if sql else {
        'Version':{'buildInfo':1}, 'Server status':{'serverStatus':1}, 'Running operations':{'currentOp':1},
        'Replica set status':{'replSetGetStatus':1},'Users':{'usersInfo':1},'Roles':{'rolesInfo':1},
        'Connection status':{'connectionStatus':1},'List databases':{'listDatabases':1},
        'Server parameters':{'getParameter':1,'featureCompatibilityVersion':1},
        'Network statistics':{'hostInfo':1},'Startup settings':{'getCmdLineOpts':1}}
    if not sql and not name:
        templates['Create database with first collection'] = None
    if name:
        if sql:
            templates.update({'Views':'SHOW FULL TABLES WHERE Table_type="VIEW";','Stored procedures':'SHOW PROCEDURE STATUS;',
                              'Triggers':'SHOW TRIGGERS;','Events':'SHOW EVENTS;','Create table':'CREATE TABLE new_table (id BIGINT PRIMARY KEY);',
                              'Drop database':'DROP DATABASE '+core.ident(name)+';'})
        else:
            templates.update({'Database statistics':{'dbStats':1},'Create collection':{'create':'new_collection'},
                              'Grant role':{'grantRolesToUser':'username','roles':[{'role':'read','db':name}]},
                              'Revoke role':{'revokeRolesFromUser':'username','roles':[{'role':'read','db':name}]},
                              'Drop database':{'dropDatabase':1}})
    if obj:
        if sql:
            q = core.ident(obj)
            templates.update({k:v+q+';' for k,v in [('Schema','SHOW CREATE TABLE '),('Indexes','SHOW INDEX FROM '),
                ('Check','CHECK TABLE '),('Analyze','ANALYZE TABLE '),('Optimize','OPTIMIZE TABLE '),
                ('Truncate','TRUNCATE TABLE '),('Drop table','DROP TABLE ')]})
            templates['Insert row'] = 'INSERT INTO '+q+' (field_name) VALUES (NULL);'
            templates['Update matching rows'] = 'UPDATE '+q+' SET field_name = NULL WHERE 1 = 0;'
            templates['Delete matching rows'] = 'DELETE FROM '+q+' WHERE 1 = 0;'
            templates['Query plan'] = 'EXPLAIN SELECT * FROM '+q+' LIMIT 100;'
            templates['Create index'] = 'CREATE INDEX idx_field ON '+q+' (field_name);'
        else:
            templates.update({'Collection statistics':{'collStats':obj},'Validate':{'validate':obj},
                              'Create index':{'createIndexes':obj,'indexes':[{'key':{'field':1},'name':'field_1'}]},
                              'Insert document':{'insert':obj,'documents':[{'field':'example'}]},
                              'Update document':{'update':obj,'updates':[{'q':{'_id':None},'u':{'$set':{'field':'example'}}}]},
                              'Delete document':{'delete':obj,'deletes':[{'q':{'_id':None},'limit':1}]},
                              'Query plan':{'explain':{'find':obj,'filter':{}}},
                              'Drop index':{'dropIndexes':obj,'index':'index_name'},
                              'Drop collection':{'drop':obj}})
    _,choice = pick(app,'Admin templates | Enter edits | Ctrl+S then RUN executes',list(templates))
    if choice:
        value = templates[choice]
        if value is None:
            name = app.ask('New database name')
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,63}',name):
                raise ValueError('Use a short database name without special characters.')
            value = {'create':app.ask('First collection name',default='new_collection')}
        editor(app,c,password,name,obj,value if sql else json.dumps(value,indent=2,ensure_ascii=False)+';')


def create_mongo(app,session,name,existing,c=None):
    database = name or app.ask('Database name').strip()
    if not database:
        return name
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,63}',database):
        raise ValueError('Use letters, digits, hyphens or underscores, up to 63 characters.')
    if not name and database in existing:
        raise ValueError('Database already listed. Open it and press N to add a collection.')
    raw = app.ask('Collection names separated by commas (blank cancels)').strip()
    if not raw:
        return name
    names = [x.strip() for x in raw.split(',')]
    if len(set(names))!=len(names) or any(not re.fullmatch(r'[A-Za-z0-9_-]{1,120}',n) for n in names):
        raise ValueError('Use distinct collection names with letters, digits, underscores or hyphens.')
    print('Create in',database,':',', '.join(names),'. MongoDB creates the database with its first collection.')
    if app.ask('Create these collections? [y/N]').lower()!='y':
        return name
    done = []
    for collection in names:
        try:
            session.db[database].command({'create':collection})
        except Exception as exc:
            receipt(app,'create-collection',False)
            reason = ('Missing createCollection privilege. On the server use P to grant readWrite on '+database
                      if getattr(exc,'code',None)==13 else failure(exc))
            problem(app,'Could not create '+collection,reason+' | Already created this run: '+(', '.join(done) or 'none'),'createCollection',exc)
            return database if done else name
        done.append(collection)
    receipt(app,'create-collection',True)
    notice('Created in '+database,', '.join(done)+' | Enter opens a collection. J in the grid imports JSON.')
    return database


def my_access(session):
    info = session.db.admin.command('connectionStatus')['authInfo']
    users = [safe(x['user'])+' in '+safe(x['db']) for x in info['authenticatedUsers']]
    roles = [safe(x['role'])+' on '+safe(x['db']) for x in info['authenticatedUserRoles']]
    notice('My MongoDB access','\n'.join([
        'Signed in: '+(', '.join(users) or 'No authenticated user'),
        'Roles reported by MongoDB:',*(roles or ['No assigned roles reported.']),
        'userAdminAnyDatabase manages accounts. Reading application data needs separate privileges.',
        'For read-only browsing, request read on the application database from an authorized administrator.',
        'On the server use P on loopback to add data access to a user administrator.',
        'U > Grant role assigns a role. Use the database that owns the user, then the application database for the role.'
    ]))


def browse(app,c,password,session):
    from db_tools import transfer
    name = None
    label = f"{c.get('server',c['engine'])} | {c['user']}@{endpoint(c)}"
    while True:
        actions = {'U':'Users and roles','E':'Editor','A':'Admin','R':'Refresh'}
        mongo = c['engine']=='mongodb'
        if mongo:
            actions = {'N':'New collection' if name else 'New database','I':'My access','P':'Grant data access',**actions}
            actions.update(F='Backup all',E='JSON commands',A='Admin templates',W='Create user from file')
        else:
            actions['O']='Open SQL file'
        if name:
            actions.update(M='Metadata',G='Query builder',H='AI query')
        actions.update({'K':'Backup','T':'Restore folder/archive' if mongo else 'Restore'})
        empty = 'No visible collections. I checks roles. B returns to databases.' if mongo and name else (
            'No visible databases. I checks roles.' if mongo else 'No visible objects.')
        try:
            items = session.objects(name) if name else session.databases()
        except Exception as exc:
            if not mongo or getattr(exc,'code',None)!=13:
                raise
            receipt(app,'list-collections-denied' if name else 'list-databases-denied',False)
            items = []
            empty = '13 | Listing denied. I checks roles. U manages access. B goes back.'
        hit,obj = pick(app,label+' / '+(name or 'Databases'),items,actions,empty=empty)
        if not hit:
            if not name:
                return
            name = None
            continue
        try:
            if hit=='T' and mongo:
                choice = app.ask('F JSON database folder (new, merge or replace) | A archive into selected database | Enter cancel').upper()
                if choice=='F':
                    name = files.restore_folder(app,c,password,session) or name
                elif choice=='A' and (name or obj):
                    transfer(app,c,password,name or obj,True)
                elif choice=='A':
                    notice('Select a database','Select an existing database for archive restore.')
                continue
            if hit=='F' and mongo:
                from db_tools import backup_all
                backup_all(app,c,password)
                continue
            if hit=='W' and mongo:
                work.create_from_file(app,c,session)
                continue
            if hit in ('G','H') and name and obj:
                draft = work.draft(app,c,session,name,obj,None,'G' if hit=='G' else 'A')
                if draft:
                    editor(app,c,password,name,obj,draft)
                continue
            if hit=='N' and mongo:
                name = create_mongo(app,session,name,items,c)
                continue
            if hit=='P' and mongo:
                from db_access import mongo_data_access
                mongo_data_access(app,c,session)
                continue
            if hit=='I' and mongo:
                my_access(session)
                continue
            if hit=='ENTER' and not name:
                name = obj
                continue
            if not name and hit in ('K','T'):
                if obj:
                    transfer(app,c,password,obj,hit=='T')
                else:
                    notice('Select a database','Create or select the destination database before restore.')
                continue
            if not name and hit=='E':
                editor(app,c,password,obj)
                continue
            if not name:
                obj = None
            def meta():
                rows = session.metadata(name,obj)
                if c['engine']=='mongodb':
                    rows = [{'sampled fields':session.fields(name,obj)},*rows]
                results(app,'Metadata / '+obj,rows)
            if hit=='ENTER':
                fields = session.fields(name,obj)
                def record(key,row,view,page,index):
                    if key in ('G','A'):
                        draft = work.draft(app,c,session,name,obj,view,key)
                        if draft:
                            editor(app,c,password,name,obj,draft)
                        return bool(draft)
                    return work.mutate(app,c,session,name,obj,{'I':'INSERT','U':'UPDATE','DETAIL':'UPDATE','D':'DELETE'}[key],row,
                                       context=(page,index,key=='DETAIL',view.fields))
                grid(app,label+' / '+name+'/'+obj,
                     lambda v,o,n:session.page(name,obj,v,o,n),core.View(fields),
                     lambda:editor(app,c,password,name,obj),meta,
                     lambda v:exchange_json(app,session,name,obj,v,c),record)
            elif hit=='O':
                path = files.choose(app,pick,'.sql')
                if path:
                    editor(app,c,password,name,obj,files.read(path,100000))
            elif hit=='M' and obj:
                meta()
            elif hit=='E':
                editor(app,c,password,name,obj)
            elif hit=='U':
                from db_access import manage
                manage(app,c,session,name)
            elif hit=='A':
                administer(app,c,password,name,obj)
            elif hit in ('K','T'):
                transfer(app,c,password,name,hit=='T')
        except Jump as jump:
            if jump.args!=('BACK',):
                raise
        except Exception as exc:
            if mongo and getattr(exc,'code',None)==13:
                operation = {'ENTER':'read-documents','M':'metadata','U':'manage-access','I':'inspect-access',
                             'T':'restore','N':'create-collection','F':'backup-all','K':'backup','P':'grant-access',
                             'W':'create-user','E':'editor','A':'admin'}.get(hit,'database-action')
                permission_denied(app,exc,operation,name or obj or 'server')
                continue
            operation = {'K':'backup','T':'restore','F':'backup-all'}.get(hit,'database-action')
            receipt(app,operation,False)
            problem(app,'Database action stopped',failure(exc),operation,exc)


def public_profile(config,login_id=None):
    profile = dict(config)
    if profile.get('user'):
        del profile['user']
        profile['login_id'] = login_id or uuid.uuid4().hex
    return profile


def unpack_profile(stored):
    # Older profiles kept the account in defaults. Move it after verified sign-in.
    data = dict(stored)
    login_id = data.pop('login_id',None)
    if login_id is None:
        return core.profile(**data)
    if not re.fullmatch('[0-9a-f]{32}',login_id) or 'user' in data:
        raise ValueError('Invalid login reference.')
    return public_profile(core.profile(**data,user='pending'),login_id)


def connection_rows(profiles):
    rows = {}
    for i, config in enumerate(profiles,1):
        c = unpack_profile(config)
        address = endpoint(c)
        if not address.startswith('mongodb+srv://'):
            address = c.get('server',c['engine'])+'://'+address
        tls = core.mysql_mode(c) if c['engine']=='mysql' else ('verified' if c['tls'] else 'NO TLS')
        status = 'Anonymous' if c.get('user')=='' else Vault('Database login',c).status()
        rows[f"{i:3} | {str(status):<23} | {tls:<15} | {c['auth']:<12} | {address}"] = c
    return rows


def explorer(app,engine,show_empty=False):
    old = app.data.get('database_profile')
    profiles = app.data.get('database_connections',[old] if old else [])
    while profiles or show_empty:
        rows = connection_rows(profiles)
        if any(c['engine']!=engine for c in rows.values()):
            raise ValueError('Unexpected engine in saved connections.')
        key,row = pick(app,'Connections | # | Automatic login         | TLS mode        | Auth DB      | Connection string',list(rows),
                       {'N':'New','R':'Sign in again','E':'Edit as new','D':'Forget'})
        if not key:
            return None,False
        if key=='N':
            return {},True
        if not row:
            continue
        selected = rows[row]
        if key=='R' and selected.get('user')!='':
            return dict(selected,_renew=True),False
        if key!='D':
            return selected,key=='E'
        if app.ask('Forget this connection and saved password? [y/N]').lower()=='y':
            vault = Vault('Database login',selected)
            if vault.path.exists():
                vault.check()
                vault.path.unlink(missing_ok=True)
            profiles = [x for x in profiles if x!=selected]
            app.remember('database_connections',profiles)
            app.remember('database_profile',profiles[0] if profiles else {})
            if not profiles:
                return None,False
    return {},True


def local_tls(engine,host,port):
    if engine=='mongodb' and core.loopback(host):
        from mongo_tls import managed
        return managed(host,port)
    return {}


def sql_server(app,previous='mysql'):
    while True:
        choice = app.ask('Server type | M MySQL | A MariaDB | X cancel',default=previous).strip().lower() or previous
        if choice in ('m','mysql'):
            return 'mysql'
        if choice in ('a','mariadb'):
            return 'mariadb'
        if choice=='x':
            return None


def client(app,engine,manage=False,*,access=False):
    old,edit = explorer(app,engine,manage)
    if old is None:
        return
    server = old.get('server',engine)
    if engine=='mysql' and edit:
        server = sql_server(app,server)
        if not server:
            return
    if server not in (engine,'mariadb') or (engine!='mysql' and server!=engine):
        raise ValueError('Invalid saved server type.')
    if not drivers(app,server,True,connecting=True):
        return
    renew = old.pop('_renew',False)
    if not edit:
        c = unpack_profile(old)
        settings = local_tls(engine,c['host'],c['port'])
        if settings:
            c.update(tls=True,ca=settings['tlsCAFile'])
    else:
        old = old or app.data.get('database_endpoint',{})
        if engine=='mysql':
            print(server,'| Use the provider database hostname, classic port and database account.')
        else:
            print('Use the database account, separate from SSH. For a server on this client use 127.0.0.1.')
        if engine=='mongodb':
            print('For DNS discovery enter mongodb+srv://cluster.example.com without credentials.')
        host = app.ask('Database hostname',default=old.get('host','127.0.0.1'))
        port = 27017 if host.startswith('mongodb+srv://') else app.ask('Port',default=str(old.get('port',core.PORTS[engine])))
        core.profile(engine,host,port,'check','admin',True)
        app.remember('database_endpoint',dict(host=host,port=int(port)))
        loopback = engine=='mongodb' and core.loopback(host)
        if loopback:
            print('For a local MongoDB configured without authentication, enter /local instead of a username.')
        if os.getenv('SKILL_NO_VAULT')!='1':
            print('Sign in once, then choose Y to encrypt your username and password for automatic login.')
        while True:
            user = app.ask('Database username (required, - cancels)',default=old.get('user','')).strip()
            if loopback and user=='/local':
                user = ''
                break
            if user=='-':
                return
            if user:
                break
            print('A database username is required. No connection attempted. Enter - to cancel.')
        auth = app.ask('Authentication database',default=old.get('auth','admin')) if engine=='mongodb' and user else ('admin' if not user else 'mysql')
        settings = local_tls(engine,host,port)
        if engine=='mysql' and not core.loopback(host):
            from mysql_check import direct,choose_mode
            same = old.get('host')==host and str(old.get('port'))==str(port)
            prior = old.get('ca','') if same else ''
            mode = choose_mode(app,server)
            if not mode:
                return
            ca = '' if mode=='REQUIRED' else app.ask('Trusted provider CA PEM file or folder (blank for system trust)',default=prior)
            c = direct(app,host,port,user,ca,mode,server)
            if not c:
                return
        else:
            plain = False
            if engine=='mongodb' and not core.loopback(host) and not host.startswith('mongodb+srv://'):
                while True:
                    mode = app.ask('MongoDB connection | Enter verified TLS | N No TLS | X cancel').strip().upper()
                    if mode in ('','N','X'):
                        break
                if mode=='X':
                    return
                plain = mode=='N'
                if plain:
                    print('No TLS: traffic can be read or modified in transit. Use a trusted private network or VPN.')
                    if app.ask('Use an unencrypted connection to '+host+':'+str(port)+'? [y/N]').lower()!='y':
                        return
                tls = not plain
                ca = app.ask('Absolute CA certificate path (blank for system trust)',default=old.get('ca','')) if tls else ''
            elif settings:
                tls,ca = True,settings['tlsCAFile']
            else:
                tls = not core.loopback(host) or app.ask('Use verified TLS on loopback? Enter = No. Y only for a TLS-enabled server [y/N]').upper()=='Y'
                ca = app.ask('Absolute CA certificate path (blank for system trust)',default=old.get('ca','')) if tls else ''
            c = core.profile(engine,host,port,user,auth,tls,ca,plain=plain)
    if edit and server=='mariadb':
        c = core.profile(**dict(c,server=server))
    if c['engine']!=engine:
        raise ValueError('Profile engine changed. Review connection settings.')
    if engine=='mysql':
        print(server,'SSL mode',core.mysql_mode(c))
    if c.get('plain'):
        print('MongoDB | NO TLS | Unencrypted connection to',endpoint(c))
    allow = c.get('user')!='' and os.getenv('SKILL_NO_VAULT')!='1'
    stored = public_profile(c) if edit else c
    vault = Vault('Database login',stored)
    password = None
    account = c.get('user')
    if allow and not edit and not renew:
        try:
            if vault.path.exists():
                saved_user,saved_password = vault.read()
                if account is None or account==saved_user:
                    account,password = saved_user,saved_password
                    print('Using encrypted database login until',vault.expires)
        except (ValueError,OSError,subprocess.SubprocessError):
            print('Login expired or unavailable. Sign in again to renew.')
    if account is None or renew:
        account = app.ask('Database username (required, - cancels)').strip()
        if not account or account=='-':
            return
    c = core.profile(**dict((k,v) for k,v in c.items() if k not in ('login_id','user')),user=account)
    automatic = bool(password)
    if not automatic and c['user']:
        if engine=='mongodb' and c['tls'] and not core.loopback(c['host']) and not c['host'].startswith('mongodb+srv://'):
            import mongo_check
            if not mongo_check.preflight(app,c['host'],c['port'],c['ca']):
                return
        print('Sign in to',endpoint(c))
        if allow:
            print('After successful login choose Y to encrypt both username and password with an expiration date.')
        else:
            print('Automatic login disabled by SKILL_NO_VAULT.')
        password = app.ask('Database password (hidden)',secret=True)
        if not password:
            return
    try:
        try:
            session = core.connect(c,password)
        except Exception as error:
            if engine=='mongodb' and not c['user'] and getattr(error,'code',None)==13:
                raise ValueError('MongoDB rejected anonymous access. Use B with a MongoDB username instead of /local.')
            if engine!='mongodb' or getattr(error,'code',None)!=18:
                raise
            print(failure(error))
            if app.ask('Retry with a different MongoDB login? [y/N]').lower()!='y':
                raise
            user = app.ask('MongoDB username (not SSH)',default=c['user'])
            auth = app.ask('Database where the user was created',default=c['auth'])
            if not user.strip():
                return
            c = core.profile(**dict(c,user=user,auth=auth))
            password = app.ask('Database password (hidden)',secret=True)
            if not password:
                return
            automatic = False
            stored = public_profile(c)
            vault = Vault('Database login',stored)
            session = core.connect(c,password)
    except Exception as exc:
        if engine=='mysql' and getattr(exc,'errno',None) in (2003,2013,2026,2055):
            from mysql_check import check
            reason = str(exc).lower()
            hint = ''
            if 'certificate' in reason or 'ssl' in reason or 'tls' in reason:
                hint = ' TLS error reported. Verify the CA and server name.'
            elif 'reset' in reason or '10054' in reason:
                hint = ' TCP connection reset by the peer or an intermediary.'
            receipt(app,'mysql-connect-'+str(exc.errno),False)
            problem(app,'MySQL connection failed',failure(exc)+hint+'\n'+check(app,c['host'],c['port'],c['ca'] if c['tls'] else None,core.mysql_mode(c)),'mysql-login',exc)
            return
        if (engine=='mongodb' and not core.loopback(c['host']) and
                type(exc).__name__ in ('ServerSelectionTimeoutError','ConnectionFailure','NetworkTimeout','AutoReconnect','SSLError','SSLCertVerificationError')):
            import mongo_check
            receipt(app,'mongodb-login',False)
            mongo_check.check(app,c['host'],c['port'],c['tls'],c['ca'])
            return
        if (engine=='mongodb' and core.loopback(c['host']) and sys.platform.startswith('linux')
                and type(exc).__name__ in ('ServerSelectionTimeoutError','ConnectionFailure','NetworkTimeout')):
            from db_listener import diagnostic
            raise ValueError(diagnostic(engine,c['host'],c['port'])+' Press S for status or M then T to test local access.') from exc
        raise
    with closing(session.db):
        receipt(app,'database-login',True)
        previous = app.data.get('database_profile')
        profiles = app.data.get('database_connections',[previous] if previous else [])
        # Re-key legacy entries only after authentication. Preserve the original expiration.
        legacy = bool(stored.get('user'))
        until = vault.expires if legacy and automatic else None
        if legacy:
            prior_vault = vault
            stored = public_profile(c)
            vault = Vault('Database login',stored)
        if not automatic and allow:
            if app.ask('Save encrypted username and password for automatic login? [y/N]').lower()=='y':
                until = expiration(lambda label: app.ask(label.removesuffix(' > ').replace('Expires [1 month','Expires [Enter or 1 = 1 month')))
        if until:
            try:
                vault.write(c['user'],password,until)
                receipt(app,'login-encrypted',True)
                notice('Automatic login saved','Encrypted username and password until '+str(until)+'. Choose this connection and press Enter to reuse.')
            except (ValueError,OSError,subprocess.SubprocessError) as exc:
                error = getattr(exc,'winerror',None)
                reason = 'Windows error '+str(error)+'. Check the Windows user profile and DPAPI.' if error else (
                    'Check vault folder permissions and Windows DPAPI or Linux systemd-creds --user.')
                notice('Login not saved',reason+' No plaintext fallback. Use R in Connections to retry.')
                if legacy and automatic:
                    stored = old
        elif not automatic and allow and vault.path.exists() and app.ask('Forget existing automatic login for this connection? [y/N]').lower()=='y':
            vault.check()
            vault.path.unlink(missing_ok=True)
        profiles = [stored]+[x for x in profiles if x!=stored and (edit or x!=old)]
        app.data['database_profile'] = stored
        app.remember('database_connections',profiles)
        if legacy and automatic and stored!=old:
            prior_vault.check()
            prior_vault.path.unlink(missing_ok=True)
        if access:
            from db_access import access_center
            return access_center(app,c,session)
        browse(app,c,password,session)



def drivers(app,engine,install=False,*,connecting=False):
    from pathlib import Path
    import importlib
    import tempfile
    import os
    import db_tools
    root = Path.home()/'.local/share/skill-db'/f'{engine}-{sys.version_info.major}.{sys.version_info.minor}'
    if root.is_dir():
        if not ui.private(root):
            raise ValueError('Unsafe driver folder. Check owner and permissions.')
        if str(root) not in sys.path:
            sys.path.insert(0,str(root))
    try:
        driver = importlib.import_module({'mysql':'mysql.connector','mariadb':'mariadb','mongodb':'pymongo'}[engine])
        if engine=='mysql' and tuple(int(x) for x in driver.__version__.split('.')[:2])<(9,2):
            raise ValueError('MySQL Connector/Python 9.2+ required for batch editing.')
        if install and not connecting:
            notice('Driver ready',driver.__name__+' '+driver.__version__)
        return True
    except ImportError:
        if not install:
            raise
    if root.exists():
        raise ValueError('Check the existing driver folder before reinstalling.')
    root.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if root.parent.resolve()!=root.parent:
        raise ValueError('Linked driver folders are unsupported.')
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        stage = Path(tmp)/'packages'
        python = db_tools.installer(app,Path(tmp))
        if not python:
            return False
        print('Install the client driver under',root,'using the configured Python package index.')
        args = [python,'-m','pip','install','--only-binary=:all:','--target',str(stage),db_tools.DRIVERS[engine]]
        try:
            if not db_tools.reviewed(app,args):
                return False
        except subprocess.CalledProcessError as exc:
            raise ValueError('Driver download failed. Check package index access, TLS and compatible wheels for '+sys.executable+'.') from exc
        db_tools.protect(stage)
        os.rename(stage,root)
        importlib.invalidate_caches()
        drivers(app,engine)
        if not connecting:
            notice('Driver installed','Choose B to connect and browse.')
        return True


def dispatch(app,engine,action):
    from db_tools import setup
    try:
        if engine=='mongodb' and action=='T':
            import mongo_check
            mongo_check.run(app)
        elif action=='U':
            client(app,engine,access=True)
        elif action=='D':
            server = sql_server(app) if engine=='mysql' else engine
            if server:
                drivers(app,server,True)
        elif action=='M':
            setup(app,engine)
            if ui.VT:
                input('Press Enter to return > ')
        else:
            client(app,engine,action=='K')
    except Jump:
        raise
    except Exception as exc:
        receipt(app,{'M':'server-setup','D':'driver-install'}.get(action,'database-login'),False)
        if action=='M':
            problem(app,'Server setup stopped',failure(exc)+'\nM > L listener | M > S service status','server-setup',exc)
            return
        problem(app,'Database action stopped',failure(exc)+'\nK reviews the saved connection. D checks the client driver.','driver-install' if action=='D' else 'database-login',exc)
