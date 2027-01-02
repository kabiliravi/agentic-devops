# SPDX-License-Identifier: GPL-3.0-only
"""Inline single-record editor. Drafts never write until explicitly saved."""
import calendar
import copy
import json
import math
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from runtime import ui
import text_editor
from db_core import ident


def secret(key):
    return bool(re.search(r'pass(word|wd)?|pwd|secret|token|api[_-]?key|private[_-]?key',str(key),re.I))


def masked(value):
    if isinstance(value,dict):
        return {k:'********' if secret(k) else masked(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):
        return [masked(v) for v in value]
    return value


def clean(value):
    return ''.join(ch if ui.printable(ch) else ' ' for ch in str(value))


def kind(meta,value):
    t = meta.get('COLUMN_TYPE','').lower()
    if t:
        if re.match(r'(tinyint\(1\)|bool|bit\(1\))',t):
            return 'bool'
        if t.startswith(('datetime','timestamp')):
            return 'datetime'
        if t.startswith(('date','time')):
            return t[:4]
        if re.match(r'(tinyint|smallint|mediumint|int|bigint|year)',t):
            return 'integer'
        if t.startswith(('decimal','numeric','float','double','real')):
            return 'number'
        return 'text'
    if isinstance(value,bool):
        return 'bool'
    if isinstance(value,int):
        return 'integer'
    if isinstance(value,float):
        return 'number'
    if isinstance(value,datetime):
        return 'datetime'
    if type(value).__name__=='ObjectId':
        return 'ObjectId'
    if isinstance(value,(list,dict)):
        return 'json'
    return 'text'


PATTERN = {'date':'YYYY-MM-DD','time':'HH:MM:SS','datetime':'YYYY-MM-DD HH:MM:SS'}
TYPES = ['text','integer','number','bool','datetime','ObjectId','json']


def parse(text,typ,sql):
    if typ in PATTERN:
        fmt = {'time':'%H:%M:%S','date':'%Y-%m-%d','datetime':'%Y-%m-%d %H:%M:%S'}[typ]
        try:
            parsed = datetime.strptime(text,fmt)
            if len(text)!=len(PATTERN[typ]):
                raise ValueError
        except ValueError:
            raise ValueError('Use '+PATTERN[typ]) from None
        return text if sql else parsed.replace(tzinfo=timezone.utc)
    if typ in ('integer','number'):
        if not re.fullmatch(r'[+-]?\d+'+(r'(?:\.\d+)?' if typ=='number' else ''),text):
            raise ValueError('Enter a valid '+typ)
        if sql:
            return text
        if typ=='integer':
            n = int(text)
            if not -(2**63)<=n<2**63:
                raise ValueError('Outside BSON integer range')
            return n
        if not math.isfinite(float(text)):
            raise ValueError('Number out of range')
        return float(text)
    if typ=='ObjectId':
        from bson import ObjectId
        if not ObjectId.is_valid(text):
            raise ValueError('Use a 24-digit hexadecimal ObjectId')
        return ObjectId(text)
    if typ=='json':
        from bson import json_util
        return json_util.loads(text)
    return text


def sql_info(session,name,obj,meta,insert):
    refs = session.rows('SELECT COLUMN_NAME,REFERENCED_TABLE_SCHEMA,REFERENCED_TABLE_NAME,REFERENCED_COLUMN_NAME '
                        'FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA=? AND TABLE_NAME=? '
                        'AND REFERENCED_TABLE_NAME IS NOT NULL',[name,obj])
    links = {r['COLUMN_NAME']:(r['REFERENCED_TABLE_SCHEMA'],r['REFERENCED_TABLE_NAME'],
                              r['REFERENCED_COLUMN_NAME']) for r in refs}
    # Some schemas use matching column names without declaring a constraint.
    candidates = {}
    for r in session.rows("SELECT TABLE_NAME,MIN(COLUMN_NAME) AS col FROM information_schema.KEY_COLUMN_USAGE "
                          "WHERE TABLE_SCHEMA=? AND CONSTRAINT_NAME='PRIMARY' AND TABLE_NAME<>? "
                          "GROUP BY TABLE_NAME HAVING COUNT(*)=1",[name,obj]):
        candidates.setdefault(r['col'],[]).append(r['TABLE_NAME'])
    for m in meta:
        k = m['COLUMN_NAME']
        if (k.lower().endswith('_id') and m['COLUMN_KEY']!='PRI' and k not in links and
                len(candidates.get(k,[]))==1):
            links[k] = (name,candidates[k][0],k)
    previews = {}
    if insert:
        for m in meta:
            k = m['COLUMN_NAME']
            if 'auto_increment' in m['EXTRA']:
                query = 'SELECT COALESCE(MAX('+ident(k)+'),0)+1 AS next_id FROM '+ident(name)+'.'+ident(obj)
                previews[k] = '~'+str(session.rows(query)[0]['next_id'])+' auto'
    return links,previews


def sql_lookup(session,ref):
    db,table,key = ref
    names = ('name','title','label','description','username','first_name','last_name','code','email_address')
    cols = ['t.'+ident(key)]
    source = ident(db)+'.'+ident(table)+' t'
    for alias,target in [('t',table),('l',table+'_l10n')]:
        meta = session.metadata(db,target)
        if alias=='l':
            if not any(m['COLUMN_NAME']==key for m in meta):
                continue
            source += ' LEFT JOIN '+ident(db)+'.'+ident(target)+' l ON t.'+ident(key)+'=l.'+ident(key)
        cols += [alias+'.'+ident(m['COLUMN_NAME']) for m in meta if m['COLUMN_NAME']!=key
                 and m['COLUMN_NAME'].lower() in names]
    cols = cols[:5]
    query = ('SELECT DISTINCT '+', '.join(col+' AS v'+str(i) for i,col in enumerate(cols))+
             ' FROM '+source+' WHERE '+' OR '.join('LOCATE(?, CAST('+col+' AS CHAR)) > 0' for col in cols)+
             ' ORDER BY v0 LIMIT 12')
    def find(term):
        return [(r['v0'],' | '.join(clean(r['v'+str(i)]) for i in range(len(cols))))
                for r in session.rows(query,[term]*len(cols))]
    return find


def mongo_lookup(session,name,obj):
    labels = [k for k in session.fields(name,obj) if k.lower() in
              ('name','title','label','code','username','first_name','last_name')][:4]
    def find(term):
        tests = [{k:{'$regex':re.escape(term),'$options':'i'}} for k in ['_id',*labels]]
        from bson import ObjectId
        if ObjectId.is_valid(term):
            tests.append({'_id':ObjectId(term)})
        rows = session.db[name][obj].find({'$or':tests} if term else {},['_id',*labels]).limit(12).max_time_ms(4000)
        return [(r['_id'],' | '.join(clean(r.get(k,'')) for k in ['_id',*labels])) for r in rows]
    return find


def move_day(day,key):
    if key in ('PGUP','PGDN'):
        year,month = divmod(day.year*12+day.month-1+(1 if key=='PGDN' else -1),12)
        return date(year,month+1,min(day.day,calendar.monthrange(year,month+1)[1]))
    return day+timedelta(days={'LEFT':-1,'RIGHT':1,'UP':-7,'DOWN':7}.get(key,0))


def leaves(value,path):
    if isinstance(value,(dict,list)) and value:
        for k in (value if isinstance(value,dict) else range(len(value))):
            yield from leaves(value[k],path+(k,))
    else:
        yield path


def get(values,path):
    item = values.get(path[0])
    for k in path[1:]:
        item = item[k]
    return item


class Draft:
    def __init__(self,original):
        self.original = original
        self.changes = {}
        self.undo,self.redo = [],[]

    def put(self,path,value,reset=False):
        key = path[0]
        new = self.changes.copy()
        if reset and key not in self.original:
            new.pop(key,None)
        else:
            if reset:
                value = get(self.original,path)
            if len(path)>1:
                root = copy.deepcopy(new.get(key,self.original.get(key)))
                parent = root
                for field in path[1:-1]:
                    parent = parent[field]
                parent[path[-1]] = value
                value = root
            if key in self.original and type(value)==type(self.original[key]) and value==self.original[key]:
                new.pop(key,None)
            else:
                new[key] = value
        self.undo = self.undo[-99:]+[self.changes]
        self.changes,self.redo = new,[]

    def travel(self,back):
        source,target = (self.undo,self.redo) if back else (self.redo,self.undo)
        if source:
            target.append(self.changes)
            self.changes = source.pop()


def read_key():
    if not ui.TTY:
        return input('Key > ') or 'ENTER'
    with text_editor.keyboard() as read:
        key = read()
    if key=='\x03':
        raise KeyboardInterrupt
    return {'\r':'ENTER','\n':'ENTER','\t':'TAB','\x13':'SAVE','\x1a':'UNDO','\x19':'REDO',
            '\x08':'BS','\x7f':'BS','\x1b':'ESC','\x18':'ESC'}.get(key,key)


def render(title,lines,selected,status,hints,extra=()):
    width,height = ui.size()
    height = max(1,height-min(len(extra),height-1))
    start = max(0,selected-height+1)
    def line(text,active):
        text = clean(text)[:width].ljust(width)
        return ui.paint(text,'30;106') if active else text
    body = [line(s,i==selected) for i,s in enumerate(lines[start:start+height],start)]
    body.extend(line(s,False) for s in extra)
    ui.frame(clean(title),body,clean(status),hints,selected,len(lines))


def truth(v):
    return v not in (None,False,0,'0',b'\0','')


def display(value,typ,hidden):
    if value is None:
        return 'NULL'
    if hidden:
        return '********'
    if typ=='bool':
        return '[x]' if truth(value) else '[ ]'
    if isinstance(value,datetime):
        return value.strftime('%Y-%m-%d %H:%M:%S')
    if isinstance(value,(dict,list)):
        return json.dumps(masked(value),default=str,ensure_ascii=False)
    return clean(value)


def detail_rows(cols,values,path,changes,cell,editing):
    lines = ['{']
    selected = 0
    def emit(p,level,last):
        nonlocal selected
        value = get(values,p)
        label = json.dumps(p[-1],ensure_ascii=False)+': ' if isinstance(p[-1],str) else ''
        prefix = '  '*level+label
        comma = '' if last else ','
        if isinstance(value,(dict,list)) and value:
            opening,closing = ('{','}') if isinstance(value,dict) else ('[',']')
            lines.append('    '+prefix+opening)
            for i,key in enumerate(value if isinstance(value,dict) else range(len(value))):
                emit(p+(key,),level+1,i==len(value)-1)
            lines.append('    '+'  '*level+closing+comma)
            return
        if p==path:
            selected = len(lines)
        marker = ('> ' if path==p else '  ')+('* ' if p[0] in changes else '  ')
        text = cell(p)
        if not (p==path and editing) and p[0] in values:
            if any(secret(part) for part in p):
                text = '"********"'
            elif isinstance(value,str) or isinstance(value,datetime):
                text = json.dumps(text,ensure_ascii=False)
            elif value is None:
                text = 'null'
        lines.append(marker+prefix+text+comma)
    for i,k in enumerate(cols):
        emit((k,),1,i==len(cols)-1)
    lines.append('}')
    return lines,selected


def edit(session,name,obj,meta,row,context,app=None):
    sql = meta is not None
    insert = row is None
    page,index,detail,fields = context
    original = row or {}
    draft = Draft(original)
    sample = page[index] if page else {}
    specs = {m['COLUMN_NAME']:m for m in meta or []}
    cols = list(specs) if sql else list(dict.fromkeys(['_id',*original,*fields] if insert else original))
    links,auto = sql_info(session,name,obj,meta,insert) if sql else ({},{'_id':'auto ObjectId'} if insert else {})
    types = {}
    find = None
    lookup_name = ''
    pos = 0
    message = ''
    if not cols:
        raise ValueError('No editable columns available.')
    mode = 'nav'
    buf = ''
    cursor = 0
    options = []
    choice = 0
    day = date.today()
    confirming = False
    def locked(key):
        m = specs.get(key,{})
        return (key in auto or 'GENERATED' in m.get('EXTRA','').replace('DEFAULT_GENERATED','')
                or (not insert and (m.get('COLUMN_KEY')=='PRI' or (not sql and key=='_id'))))
    def required(key):
        m = specs.get(key,{})
        return m.get('IS_NULLABLE')=='NO' and m.get('COLUMN_DEFAULT') is None and not locked(key)
    if insert:
        for k in cols:
            m = specs.get(k,{})
            if (not locked(k) and k not in links and m.get('COLUMN_KEY')=='PRI' and
                    m.get('COLUMN_TYPE','').lower() in ('char(36)','varchar(36)','uuid') and m.get('COLUMN_DEFAULT') is None):
                draft.put((k,),str(uuid.uuid4()))
    if not detail:
        pos = next((i for i,k in enumerate(cols) if not locked(k) and k not in draft.changes),0)
    while True:
        values = {**original,**draft.changes}
        paths = [p for k in cols for p in (leaves(values.get(k),(k,)) if detail else [(k,)])]
        pos = min(pos,len(paths)-1)
        path = paths[pos]
        key = path[0]
        hidden = any(secret(part) for part in path)
        value = get(values,path)
        typ = types.get(path,kind(specs.get(key,{}),value if value is not None else sample.get(key)))
        def cell(p):
            k = p[0]
            v = get(values,p)
            if p==path and mode in ('type','new','find'):
                text = '*'*len(buf) if hidden and mode=='type' else buf
                marker = '\u258f' if ui._RTL.search(text) else '|'
                return text[:cursor]+marker+text[cursor:]
            if k not in values:
                return auto.get(k,'<required>' if required(k) else '<default>' if sql else '<unset>')
            return display(v,types.get(p,kind(specs.get(k,{}),v)),any(secret(s) for s in p))
        title = ('Insert' if insert else 'Detail' if detail else 'Update')+' / '+name+'.'+obj+' | '+str(len(draft.changes))+' changed'
        width,_ = ui.size()
        if detail:
            lines,selected = detail_rows(cols,values,path,draft.changes,cell,mode in ('type','find'))
        else:
            count = max(1,min(len(cols),width//22))
            size = max(6,(width-4)//count-3)
            start = max(0,min(pos-count//2,len(cols)-count))
            show = cols[start:start+count]
            def line(items):
                return ' | '.join((v if len(v)<=size else v[:size-2]+'..').ljust(size) for v in map(clean,items))
            lines = ['    '+line(('>' if k==key else '')+('*' if k in draft.changes else '')+k for k in show)]
            selected = 1 if insert else index+1
            for i,r in enumerate(([{}]+page) if insert else page,1):
                if i==selected:
                    lines.append((' +  ' if insert else ' >  ')+line(('['+cell((k,))+']') if k==key else cell((k,)) for k in show))
                else:
                    lines.append('    '+line(display(r.get(k),kind(specs.get(k,{}),r.get(k)),secret(k)) for k in show))
        extra = []
        field = '.'.join(map(str,path))
        hints = ['Enter Edit','Tab Next','S Save','Esc Cancel','Z Undo','Y Redo','R Reset','V View','N NULL']
        if not sql and insert:
            hints.insert(0,'F3 Add field')
        if not sql:
            hints.append('L Reference')
            if insert or value is None:
                hints.append('F6 Type')
        info = PATTERN.get(typ,typ)
        if locked(key):
            info = 'read only' if key not in auto else 'server assigned'
        elif key in links:
            info = 'Enter searches '+links[key][1]+' | F2 type'
        elif typ=='bool':
            info = 'Space toggles'
        elif typ in ('number','integer'):
            info = '+/- step | Enter type'
        elif typ in PATTERN:
            info += ' | C picker'
        elif key.lower().endswith('id') and typ=='text':
            info += ' | G UUID'
        if mode=='calendar':
            extra = [day.strftime('%B %Y')+'   Arrows move | PgUp/PgDn month | Enter select',' Mo  Tu  We  Th  Fr  Sa  Su']
            extra += [''.join(('['+str(d).rjust(2)+']' if d==day.day else f' {d:2} ' if d else '    ') for d in week)
                      for week in calendar.monthcalendar(day.year,day.month)]
        if mode=='clock':
            extra = ['Time  '+buf[-8:]+'   Left/Right choose hour, minute or second | Up/Down change | Enter accept',
                     '      '+' '*(choice*3)+'^^']
        if mode=='find':
            first = max(0,choice-max(1,ui.size()[1]-3))
            extra = ['Search '+lookup_name+' | '+buf]+[('> ' if i==choice else '  ')+v for i,(_,v) in enumerate(options) if i>=first]
            if not options:
                extra.append('No matches. Edit search or Esc to cancel.')
        if mode!='nav':
            hints = ['Enter Accept','Esc Back','Tab Next','Ctrl+U Clear','Ctrl+S Save']
        if mode=='nav' and not message:
            if not locked(key) and typ in PATTERN:
                hints.insert(0,'C Picker')
            if not locked(key) and typ=='bool':
                hints.insert(0,'Space Toggle')
        if confirming:
            extra = ['* '+k+' = '+display(v,kind(specs.get(k,{}),v),secret(k)) for k,v in draft.changes.items()]
            hints = ['Y Save to database','Enter Back','Esc Back']
        status = message or (field+' | '+info+' | '+cell(path))
        if mode=='type':
            status = message or (field+' | '+info+' | '+cell(path)[max(0,cursor-max(8,width-len(field)-len(info)-12)):])
        if mode=='new':
            status = 'New field name | '+buf+'|'
        if confirming:
            status = 'Save '+str(len(draft.changes))+' fields to '+name+'.'+obj+'? [y/N]  '+', '.join(draft.changes)
        render(title,lines,selected,status,hints,extra)
        message = ''
        event = read_key()
        if confirming:
            if event in ('Y','y'):
                return draft.changes
            confirming = False
            continue
        if mode!='nav' and event=='UNDO':
            mode = 'nav'
            continue
        if mode!='nav' and event=='ESC':
            mode = 'nav'
            continue
        try:
            if mode=='calendar':
                if event=='ENTER':
                    buf = day.isoformat()
                    if typ=='datetime':
                        buf += ' '+(display(value,typ,False)[11:19] or '00:00:00')
                        choice,mode = 0,'clock'
                    else:
                        draft.put(path,buf)
                        mode = 'nav'
                else:
                    day = move_day(day,event)
                continue
            if mode=='clock':
                if event=='ENTER':
                    draft.put(path,parse(buf,typ,sql))
                    mode = 'nav'
                elif event in ('LEFT','RIGHT'):
                    choice = (choice+(1 if event=='RIGHT' else -1))%3
                elif event in ('UP','DOWN'):
                    parts = buf[-8:].split(':')
                    parts[choice] = '%02d'%((int(parts[choice])+(1 if event=='UP' else -1))%(24 if choice==0 else 60))
                    buf = buf[:-8]+':'.join(parts)
                continue
            if mode in ('new','find','type'):
                if event in ('ENTER','TAB','SAVE'):
                    if mode=='new':
                        if not buf or '.' in buf or buf.startswith('$') or buf in cols or not buf.isprintable():
                            raise ValueError('Choose a new plain field name')
                        cols.append(buf)
                        pos = len(cols)-1
                        detail = False
                    elif mode=='find':
                        if not options:
                            raise ValueError('Select a match')
                        draft.put(path,options[choice][0])
                    elif not hidden or buf:
                        draft.put(path,parse(buf,typ,sql))
                    mode = 'nav'
                    if event=='TAB':
                        pos = (pos+1)%len(paths)
                    if event!='SAVE':
                        continue
                else:
                    old = buf
                    if event in ('UP','DOWN') and mode=='find':
                        choice = max(0,min(len(options)-1,choice+(1 if event=='DOWN' else -1)))
                    elif event in ('UP','DOWN') and typ in ('number','integer') and mode=='type':
                        buf = str(Decimal(buf or '0')+(1 if event=='UP' else -1))
                        cursor = len(buf)
                    elif event=='BS' and cursor:
                        buf,cursor = buf[:cursor-1]+buf[cursor:],cursor-1
                    elif event=='DEL':
                        buf = buf[:cursor]+buf[cursor+1:]
                    elif event in ('LEFT','RIGHT','HOME','END'):
                        cursor = max(0,min(len(buf),{'LEFT':cursor-1,'RIGHT':cursor+1,'HOME':0,'END':len(buf)}[event]))
                    elif event=='\x15':
                        buf,cursor = '',0
                    else:
                        add = (event[1] or '') if isinstance(event,tuple) else event if len(event)==1 else ''
                        if ui.printable(add) and len(buf)+len(add)<=65536:
                            buf,cursor = buf[:cursor]+add+buf[cursor:],cursor+len(add)
                    if mode=='find' and old!=buf:
                        options,choice = find(buf),0
                    continue
            if isinstance(event,tuple):
                continue
            hit = event.upper()
            if hit=='ESC':
                return None
            if hit in ('TAB','RIGHT','DOWN','UP','LEFT'):
                pos = (pos+(-1 if hit in ('LEFT','UP') else 1))%len(paths)
            elif hit in ('S','SAVE'):
                missing = [k for k in cols if required(k) and draft.changes.get(k) is None]
                if missing and insert:
                    pos = next(i for i,p in enumerate(paths) if p[0]==missing[0])
                    raise ValueError('Required: '+', '.join(missing))
                if not draft.changes:
                    raise ValueError('Nothing changed')
                confirming = True
            elif hit in ('Z','UNDO','Y','REDO'):
                draft.travel(hit in ('Z','UNDO'))
            elif hit=='V':
                detail = not detail
                pos = cols.index(key) if not detail else sum(len(list(leaves(values.get(k),(k,)))) for k in cols[:cols.index(key)])
            elif hit=='F3' and insert and not sql:
                mode,buf,cursor = 'new','',0
            elif locked(key):
                message = 'Read only. Tab moves to the next field.'
            elif hit=='R':
                draft.put(path,None,True)
            elif hit=='N':
                if specs.get(key,{}).get('IS_NULLABLE')=='NO':
                    raise ValueError('This column does not accept NULL')
                draft.put(path,None)
            elif hit=='F6' and not sql and (insert or value is None):
                types[path] = TYPES[(TYPES.index(typ)+1)%len(TYPES)]
            elif hit=='ENTER' and key in links and not hidden:
                lookup_name = links[key][1]
                find = sql_lookup(session,links[key])
                options = find('')
                mode,buf,cursor,choice = 'find','',0,0
            elif hit=='L' and not sql and not hidden:
                from db_client import pick
                _,lookup_name = pick(app,'Reference collection | Enter searches IDs and names',session.objects(name))
                if not lookup_name:
                    continue
                find = mongo_lookup(session,name,lookup_name)
                options = find('')
                mode,buf,cursor,choice = 'find','',0,0
            elif hit=='G' and typ=='text' and key.lower().endswith('id') and key not in links and not hidden:
                draft.put(path,str(uuid.uuid4()))
            elif hit in ('ENTER',' ') and typ=='bool':
                draft.put(path,int(not truth(value)) if sql else not truth(value))
            elif hit in ('+','-') and typ in ('integer','number') and key not in links:
                draft.put(path,parse(str(Decimal(str(value or 0))+(1 if hit=='+' else -1)),typ,sql))
            elif hit=='C' and typ in PATTERN:
                if typ=='time':
                    buf,choice,mode = str(value or '00:00:00').zfill(8),0,'clock'
                else:
                    day = date.fromisoformat(str(value)[:10]) if value else date.today()
                    mode = 'calendar'
            elif hit in ('ENTER','F2'):
                if typ=='json' and not insert:
                    raise ValueError('Press V to edit individual nested values')
                if not hidden and isinstance(value,str) and not ui.printable(value) and value:
                    raise ValueError('Use the query editor for multiline values')
                if hidden and value is not None:
                    message = 'Hidden value | type a replacement or Esc to keep original'
                buf = '' if value is None or hidden else display(value,typ,False)
                mode,cursor = 'type',len(buf)
                if not message:
                    message = 'Editing '+field+' | '+info+' | Ctrl+U clears'
        except (ValueError,InvalidOperation,OverflowError) as exc:
            message = 'Invalid value' if hidden else str(exc)
