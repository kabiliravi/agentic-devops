# SPDX-License-Identifier: GPL-3.0-only
"""User-selected database files on the client machine."""
import json
import os
import re
from dataclasses import asdict

from db_core import View
from db_tools import path_for


def choose(app, pick, suffix, saving=False):
    history = app.data.get('database_folders', [])
    new = 'Enter a different folder'
    folder = new
    if history:
        _, folder = pick(app, 'Client folders | B cancel', history + [new])
    if folder == new:
        folder = app.ask('Existing absolute folder on this client (blank cancels)')
    if not folder:
        return
    root = path_for(folder, folder=True)
    app.remember('database_folders', ([str(root)] + [x for x in history if x != str(root)])[:12])
    if saving:
        name = app.ask('New filename ending in ' + suffix + ' (blank cancels)')
        if not name:
            return
        if not name.lower().endswith(suffix):
            name += suffix
        if re.search(r'[\\/:*?"<>|\x00-\x1f]', name) or (root/name).is_reserved():
            raise ValueError('Enter a filename without folders or special characters.')
        return root/name
    files = sorted(p.name for p in root.iterdir() if p.suffix.lower() == suffix and p.is_file() and not p.is_symlink())
    if not files:
        raise ValueError('No ' + suffix + ' files in this folder.')
    _, name = pick(app, str(root), files)
    if name:
        return path_for(root/name)


def read(path, limit=32*1024*1024):
    with path.open('rb') as stream:
        data = stream.read(limit+1)
    if len(data) > limit:
        raise ValueError(f'File exceeds {limit} bytes. Split it first.')
    return data.decode('utf-8-sig')


def save(path, chunks):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise ValueError('File already exists. Choose a new name.')
    try:
        with os.fdopen(fd, 'w', encoding='utf8', newline='\n') as stream:
            stream.writelines(chunks)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def preset(view):
    data = asdict(view)
    del data['fields']
    return json.dumps(data, indent=2)


def restore(text, fields):
    data = json.loads(text)
    if not isinstance(data, dict) or set(data) != {'conditions','sort','mode','search'}:
        raise ValueError('Choose a saved filter JSON file.')
    for key, size in [('conditions',3), ('sort',2)]:
        if not isinstance(data[key],list) or any(not isinstance(item,list) or len(item)!=size for item in data[key]):
            raise ValueError('Invalid filter or sort list.')
        data[key] = tuple(map(tuple,data[key]))
    return View(fields, **data)


def documents(cursor):
    from bson import json_util
    yield '[\n'
    for i, doc in enumerate(cursor):
        if i:
            yield ',\n'
        yield json_util.dumps(doc, json_options=json_util.CANONICAL_JSON_OPTIONS)
    yield '\n]\n'


def validate(docs):
    if isinstance(docs, dict):
        docs = [docs]
    if not isinstance(docs, list) or not docs:
        raise ValueError('Expected a document or nonempty JSON array.')
    for doc in docs:
        if not isinstance(doc, dict) or not doc or any(k.startswith('$') or '.' in k or '\0' in k for k in doc):
            raise ValueError('Expected documents with plain top-level field names.')
        if '_id' in doc and (doc['_id'] is None or isinstance(doc['_id'], (dict,list))):
            raise ValueError('Use a non-null scalar _id or omit it.')
    return docs


def apply_documents(collection, docs):
    from bson import BSON
    from bson.regex import Regex
    docs = validate(docs)
    for doc in docs:
        if isinstance(doc.get('_id'), Regex) or len(BSON.encode(doc)) > 16*1024*1024:
            raise ValueError('Unsupported _id or oversized document.')
    inserted = modified = matched = 0
    for doc in docs:
        values = {k:v for k,v in doc.items() if k!='_id'}
        if '_id' not in doc:
            collection.insert_one(doc)
            inserted += 1
        else:
            update = {'$set':values} if values else {'$setOnInsert':{'_id':doc['_id']}}
            result = collection.update_one({'_id':{'$eq':doc['_id']}}, update, upsert=True)
            matched += result.matched_count
            modified += result.modified_count
            inserted += int(result.upserted_id is not None)
    return f'{inserted} inserted, {matched} matched, {modified} modified'


def sql_documents(session,name,obj,view):
    from datetime import date,time,timedelta
    from decimal import Decimal
    def encode(value):
        if isinstance(value,(date,time,timedelta,Decimal)):
            return str(value)
        raise ValueError('Binary or unsupported column. Use a native backup instead.')
    offset = 0
    yield '[\n'
    while True:
        rows = session.page(name,obj,view,offset,500)
        for row in rows[:500]:
            if offset:
                yield ',\n'
            yield json.dumps(row,default=encode,allow_nan=False)
            offset += 1
        if len(rows)<=500:
            break
    yield '\n]\n'


def sql_import(session,name,obj,docs):
    from contextlib import closing
    from db_core import ident
    meta = session.metadata(name,obj)
    allowed = {r['COLUMN_NAME'] for r in meta if 'GENERATED' not in r['EXTRA'].replace('DEFAULT_GENERATED','')}
    keys = [r['COLUMN_NAME'] for r in meta if r['COLUMN_KEY']=='PRI']
    if not keys or not docs or not isinstance(docs,list):
        raise ValueError('Import requires a primary key and a nonempty JSON array.')
    for row in docs:
        if (not isinstance(row,dict) or not row or not set(row)<=allowed or
                any(type(v) not in (str,int,float,bool,type(None)) for v in row.values()) or
                any(k in row for k in keys) and not all(row.get(k) is not None for k in keys)):
            raise ValueError('Use writable columns, scalar values and either all primary key fields or none.')
    table = ident(name)+'.'+ident(obj)
    where = ' AND '.join(ident(k)+'=?' for k in keys)
    inserts = updates = 0
    session.db.start_transaction()
    try:
        with closing(session.db.cursor(prepared=True)) as cur:
            for row in docs:
                found = False
                if keys[0] in row:
                    values = tuple(row[k] for k in keys)
                    cur.execute('SELECT 1 FROM '+table+' WHERE '+where+' FOR UPDATE',values)
                    found = bool(cur.fetchall())
                if found:
                    change = [k for k in row if k not in keys]
                    if change:
                        sets = ','.join(ident(k)+'=?' for k in change)
                        cur.execute('UPDATE '+table+' SET '+sets+' WHERE '+where,tuple(row[k] for k in change)+values)
                        updates += cur.rowcount
                else:
                    columns = ','.join(map(ident,row))
                    cur.execute('INSERT INTO '+table+' ('+columns+') VALUES ('+','.join(['?']*len(row))+')',tuple(row.values()))
                    inserts += 1
        session.db.commit()
    except BaseException:
        session.db.rollback()
        raise
    return f'{inserts} inserted, {updates} modified'
