# SPDX-License-Identifier: GPL-3.0-only
"""Database adapters. Generated queries accept data, never query fragments."""
import json
from skill_progress import busy
import re
from contextlib import closing
from dataclasses import dataclass

PORTS = {'mysql':3306,'mongodb':27017}
OPS = {'=':'$eq','!=':'$ne','>':'$gt','>=':'$gte','<':'$lt','<=':'$lte'}
LOCAL = ('127.0.0.1','localhost','::1')


def loopback(host):
    import ipaddress
    if host in LOCAL:
        return True
    try:
        return ipaddress.IPv4Address(host).is_loopback
    except ValueError:
        return False


def mysql_mode(c):
    return c.get('ssl_mode') or ('VERIFY_IDENTITY' if c['tls'] else 'DISABLED')


def profile(engine,host,port,user,auth,tls,ca='',ssl_mode=None,server=None,plain=False):
    srv = engine=='mongodb' and host.startswith('mongodb+srv://')
    if srv and not re.fullmatch(r'mongodb\+srv://[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+){2,}',host):
        raise ValueError('Use mongodb+srv://cluster.example.com without credentials or options.')
    anonymous = engine=='mongodb' and loopback(host) and user==''
    if (engine not in PORTS or not srv and not re.fullmatch(r'[A-Za-z0-9_:][A-Za-z0-9_.:-]{0,252}',host)
            or not str(port).isdigit() or not 1<=int(port)<=65535
            or (not user and not anonymous) or not user.isprintable() or not isinstance(tls,bool)
            or not re.fullmatch(r'[A-Za-z0-9_-]+',auth)):
        raise ValueError('Check host, port, user and authentication database.')
    if plain and (plain is not True or engine!='mongodb' or srv or tls or ca or loopback(host)):
        raise ValueError('No TLS is a separate direct MongoDB setting. Do not specify a CA or SRV address.')
    if not loopback(host) and not tls and not plain:
        raise ValueError('Remote hosts require verified TLS. A trusted loopback tunnel is also supported.')
    if ca:
        from pathlib import Path
        if not Path(ca).is_absolute() or not Path(ca).is_file():
            raise ValueError('Use an absolute path to an existing CA file.')
    result = dict(engine=engine,host=host,port=int(port),user=user,auth=auth,tls=tls,ca=ca)
    if plain:
        result['plain'] = True
    if server is not None:
        if engine!='mysql' or server!='mariadb':
            raise ValueError('Unknown database server type.')
        if ssl_mode=='VERIFY_CA':
            raise ValueError('For MariaDB choose V to verify the hostname and CA.')
        result['server'] = server
    if ssl_mode is not None:
        if engine!='mysql' or not tls or ssl_mode not in ('VERIFY_IDENTITY','VERIFY_CA','REQUIRED'):
            raise ValueError('Invalid TLS mode for this connection.')
        if ssl_mode=='REQUIRED' and ca:
            raise ValueError('Choose a verified mode to use a CA.')
        if ssl_mode!='VERIFY_IDENTITY':
            result['ssl_mode'] = ssl_mode
    return result


def required_connection(**options):
    from mysql.connector.connection import MySQLConnection
    from mysql.connector.constants import ClientFlag

    class RequireTLS(MySQLConnection):
        def _do_handshake(self):
            # Connector/Python 9.x otherwise clears SSL and continues to login.
            super()._do_handshake()
            if not self._client_flags & ClientFlag.SSL:
                raise ValueError('Server did not offer TLS. Login stopped before authentication.')

    connection = RequireTLS(**options)
    if not connection.is_secure:
        connection.close()
        raise ValueError('TLS required. Connection closed.')
    return connection


@busy('Connecting to database')
def connect(config,password):
    c = profile(**config)
    if c['user'] and (not password or not password.isprintable()):
        raise ValueError('A nonempty printable password is required.')
    opts = dict(host=c['host'],port=c['port'],password=password)
    if c['engine']=='mysql':
        mode = mysql_mode(c)
        if c.get('server')=='mariadb':
            import mariadb
            from mariadb.constants import CLIENT
            if c['ca']:
                opts['ssl_ca'] = c['ca']
            db = mariadb.connect(**opts,user=c['user'],autocommit=True,connect_timeout=12,
                local_infile=False,ssl=c['tls'],ssl_verify_cert=mode=='VERIFY_IDENTITY',
                client_flag=CLIENT.MULTI_STATEMENTS)
            if c['tls'] and not db.tls_cipher:
                db.close()
                raise ValueError('MariaDB did not establish TLS.')
            return MySQL(db,maria=True)
        import mysql.connector
        factory = required_connection if mode=='REQUIRED' else mysql.connector.connect
        db = factory(**opts,user=c['user'],autocommit=True,
            connection_timeout=12,allow_local_infile=False,ssl_disabled=not c['tls'],
            ssl_verify_cert=mode in ('VERIFY_CA','VERIFY_IDENTITY'),ssl_verify_identity=mode=='VERIFY_IDENTITY',ssl_ca=c['ca'] or None)
        return MySQL(db)
    from pymongo import MongoClient
    if c['host'].startswith('mongodb+srv://'):
        opts.pop('port')
    if c['ca']:
        opts['tlsCAFile'] = c['ca']
    if c['user']:
        opts.update(username=c['user'],authSource=c['auth'])
    else:
        opts.pop('password')
    db = MongoClient(**opts,tls=c['tls'],
                     serverSelectionTimeoutMS=12000,connectTimeoutMS=12000)
    try:
        db.admin.command('ping')
        if not c['user']:
            db.list_database_names()
    except Exception:
        db.close()
        raise
    return Mongo(db)


def ident(value):
    if not isinstance(value,str) or not value or not value.isprintable():
        raise ValueError('Unsupported identifier.')
    return '\x60'+value.replace('\x60','\x60\x60')+'\x60'


@dataclass(frozen=True)
class View:
    fields: tuple
    conditions: tuple = ()
    mode: str = 'AND'
    search: str = ''
    sort: tuple = ()

    def __post_init__(self):
        if self.mode not in ('AND','OR') or not isinstance(self.search,str):
            raise ValueError('Expected AND or OR.')
        for field,op,value in self.conditions:
            if field not in self.fields or op not in (*OPS,'contains','null','exists'):
                raise ValueError('Select a listed column and operator.')
            if type(value) not in (str,float,int,bool,type(None)):
                raise ValueError('Only scalar comparisons are accepted.')
        for field,direction in self.sort:
            if field not in self.fields or direction not in ('ASC','DESC'):
                raise ValueError('Choose listed sort columns and ASC or DESC.')

    def sql(self,literal=None):
        clauses,params = [],[]
        def bind(value):
            if literal:
                return literal(value)
            params.append(value)
            return '?'
        for field,op,value in self.conditions:
            col = ident(field)
            if op in ('null','exists'):
                clauses.append(col+(' IS NULL' if op=='null' else ' IS NOT NULL'))
            elif op=='contains':
                clauses.append('LOCATE('+bind(str(value))+', CAST('+col+' AS CHAR)) > 0')
            else:
                clauses.append(col+' '+op+' '+bind(value))
        parts = ['('+(' '+self.mode+' ').join(clauses)+')'] if clauses else []
        if self.search and self.fields:
            parts.append('('+' OR '.join('LOCATE('+bind(self.search)+', CAST('+ident(f)+' AS CHAR)) > 0' for f in self.fields)+')')
        where = ' WHERE '+' AND '.join(parts) if parts else ''
        order = ' ORDER BY '+', '.join(ident(f)+' '+d for f,d in self.sort) if self.sort else ''
        return where+order,params

    def mongo(self):
        if any(not f or f.startswith('$') or '.' in f or '\0' in f for f in self.fields):
            raise ValueError('Use top-level fields without dots or operator prefixes.')
        clauses = []
        for field,op,value in self.conditions:
            if op=='contains':
                check = {'$regex':re.escape(str(value)),'$options':'i'}
            elif op in ('null','exists'):
                check = {'$type':10} if op=='null' else {'$exists':True}
            else:
                check = {OPS[op]:value}
            clauses.append({field:check})
        parts = [{'$'+self.mode.lower():clauses}] if clauses else []
        if self.search and self.fields:
            parts.append({'$or':[{f:{'$regex':re.escape(self.search),'$options':'i'}} for f in self.fields]})
        return {'$and':parts} if parts else {}


def mongo_batch(text):
    from bson import json_util
    commands = []
    while text.strip():
        text = text.lstrip()
        obj,end = json.JSONDecoder().raw_decode(text)
        if not isinstance(obj,dict) or not obj:
            raise ValueError('Each MongoDB command must be a JSON object.')
        commands.append(json_util.loads(text[:end]))
        text = text[end:].lstrip()
        if text and not text.startswith(';'):
            raise ValueError('Separate commands with a semicolon.')
        text = text[1:]
    return commands


class MySQL:
    def __init__(self,db,maria=False):
        self.db = db
        self.maria = maria

    @busy('Reading database')
    def rows(self,query,params=()):
        with closing(self.db.cursor(binary=True) if self.maria else self.db.cursor(prepared=True)) as cur:
            cur.execute(query,tuple(params) if params else None)
            keys = [d[0] for d in cur.description] if self.maria else cur.column_names
            return [dict(zip(keys,row)) for row in cur.fetchall()]

    @busy('Listing databases')
    def databases(self):
        return [r['SCHEMA_NAME'] for r in self.rows('SELECT SCHEMA_NAME FROM information_schema.SCHEMATA ORDER BY SCHEMA_NAME')]

    @busy('Loading tables and collections')
    def objects(self,name):
        return [r['TABLE_NAME'] for r in self.rows('SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA=? ORDER BY TABLE_NAME',[name])]

    @busy('Reading metadata')
    def metadata(self,name,obj):
        return self.rows('SELECT COLUMN_NAME,COLUMN_TYPE,IS_NULLABLE,COLUMN_KEY,COLUMN_DEFAULT,EXTRA FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=? AND TABLE_NAME=? ORDER BY ORDINAL_POSITION',[name,obj])

    @busy('Reading fields')
    def fields(self,name,obj):
        meta = self.metadata(name,obj)
        self.primary = tuple(r['COLUMN_NAME'] for r in meta if r['COLUMN_KEY']=='PRI')
        return tuple(r['COLUMN_NAME'] for r in meta)

    @busy('Loading records')
    def page(self,name,obj,view,offset,size):
        suffix,params = view.sql()
        keys = [ident(k) for k in getattr(self,'primary',()) if k in view.fields and k not in dict(view.sort)]
        if keys:
            suffix += (', ' if view.sort else ' ORDER BY ')+', '.join(keys)
        table = ident(name)+'.'+ident(obj)
        return self.rows('SELECT * FROM '+table+suffix+' LIMIT ? OFFSET ?',params+[size+1,offset])

    def run(self,name,text,show):
        if name:
            self.db.database = name
        # Keep the command connection isolated. Its caller closes the connection
        # even when a reader exits with unread pages.
        cur = self.db.cursor()
        try:
            with busy('Executing SQL'):
                cur.execute(text)
            while True:
                if cur.description if self.maria else cur.with_rows:
                    keys = [d[0] for d in cur.description] if self.maria else cur.column_names
                    while True:
                        with busy('Fetching results'):
                            chunk = cur.fetchmany(100)
                        if not chunk:
                            break
                        # Leaving this result skips its remaining pages, not later statements.
                        if not show([dict(zip(keys,row)) for row in chunk]):
                            while cur.fetchmany(100):
                                pass
                            break
                else:
                    show([{'Affected rows':cur.rowcount}])
                if not cur.nextset():
                    break
        finally:
            cur.close()


class Mongo:
    def __init__(self,db):
        self.db = db

    @busy('Listing databases')
    def databases(self):
        return sorted(self.db.list_database_names())

    @busy('Loading tables and collections')
    def objects(self,name):
        return sorted(self.db[name].list_collection_names(authorizedCollections=True, nameOnly=True))

    @busy('Reading metadata')
    def metadata(self,name,obj):
        return list(self.db[name][obj].list_indexes())

    @busy('Reading fields')
    def fields(self,name,obj):
        names = dict.fromkeys(k for row in self.db[name][obj].find().limit(50) for k in row)
        return tuple(k for k in names if k and k.isprintable() and not k.startswith('$') and '.' not in k) or ('_id',)

    def cursor(self,name,obj,view):
        order = [(key,1 if direction=='ASC' else -1) for key,direction in view.sort]
        if '_id' not in dict(order):
            order.append(('_id',1))
        return self.db[name][obj].find(view.mongo()).sort(order)

    @busy('Loading records')
    def page(self,name,obj,view,offset,size):
        return list(self.cursor(name,obj,view).skip(offset).limit(size+1).max_time_ms(30000))

    def run(self,name,text,show):
        for command in mongo_batch(text):
            with busy('Executing MongoDB command'):
                result = self.db[name or 'admin'].command(command)
            cursor = result.get('cursor')
            if not cursor:
                show([result])
                continue
            batch = cursor.get('firstBatch',[])
            while True:
                if not show(batch) or not cursor.get('id'):
                    break
                collection = cursor['ns'].split('.',1)[1]
                with busy('Fetching results'):
                    cursor = self.db[name or 'admin'].command({'getMore':cursor['id'],'collection':collection,'batchSize':100})['cursor']
                batch = cursor.get('nextBatch',[])
