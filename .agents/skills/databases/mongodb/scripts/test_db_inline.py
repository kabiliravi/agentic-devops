# SPDX-License-Identifier: GPL-3.0-only
import unittest
from datetime import date,datetime
from uuid import UUID
from unittest.mock import Mock,patch

import runtime
import db_inline as ed


def column(k,t,primary=False,extra=''):
    return dict(COLUMN_NAME=k,COLUMN_TYPE=t,COLUMN_KEY='PRI' if primary else '',
                EXTRA=extra,IS_NULLABLE='NO',COLUMN_DEFAULT=None)


class Inline(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.session.rows.return_value = []
        self.row = {'id':5,'amount':3,'active':1,'password':'old-secret'}
        self.meta = [column('id','int',True),column('amount','int'),column('active','tinyint(1)'),
                     column('password','varchar(128)')]

    def edit(self,keys,row,meta,detail=False,sample=None):
        page = [row or sample] if row or sample else []
        with patch.object(ed,'read_key',side_effect=keys),patch.object(ed.ui,'frame') as frames:
            result = ed.edit(self.session,'db','users',meta,row,(page,0,detail,tuple(row or sample or {})))
        self.assertNotIn('old-secret',str(frames.call_args_list))
        return result

    def test_undo_redo_reset_toggle(self):
        self.assertEqual(self.edit(['+','z','y','TAB',' ','s','y'],self.row,self.meta),{'amount':'4','active':0})
        self.assertEqual(self.edit(['+','r','TAB',' ','SAVE','y'],self.row,self.meta),{'active':0})
        self.assertIsNone(self.edit(['+','s','n','ESC'],self.row,self.meta))

    def test_insert_uuid_auto_and_required(self):
        meta = [column('id','varchar(36)',True),column('name','varchar(128)')]
        out = self.edit(['s','ENTER','A','b','ENTER','SAVE','y'],None,meta)
        self.assertEqual(UUID(out['id']).version,4)
        self.assertEqual(out['name'],'Ab')
        self.session.rows.side_effect = [[],[],[{'next_id':18}]]
        auto = [column('id','int',True,'auto_increment'),meta[1]]
        self.assertEqual(self.edit(['ENTER','x','SAVE','y'],None,auto),{'name':'x'})
        self.assertIn('MAX(',self.session.rows.call_args.args[0])

    def test_picker_and_typed_date(self):
        self.assertEqual(ed.move_day(date(2024,1,31),'PGDN'),date(2024,2,29))
        with self.assertRaises(ValueError):
            ed.parse('2025-02-29','date',True)
        row = {'dt':'2024-02-28 20:15:00'}
        self.assertEqual(self.edit(['c','RIGHT','ENTER','UP','ENTER','s','y'],row,[column('dt','datetime')]),
                         {'dt':'2024-02-29 21:15:00'})
        self.assertEqual(ed.parse('09:34:59','time',True),'09:34:59')

    def test_lookup_incremental(self):
        self.session.rows.side_effect = [[],[{'col':'profile_id','TABLE_NAME':'profile'}],
                                         [{'v0':'one','v1':'Alex'}],[{'v0':'two','v1':'Pat'}]]
        self.session.metadata.side_effect = [[column('profile_id','varchar(36)'),column('name','text')],[]]
        self.assertEqual(self.edit(['ENTER','P','ENTER','s','y'],None,[column('profile_id','varchar(36)')]),
                         {'profile_id':'two'})
        q,args = self.session.rows.call_args.args
        self.assertEqual(args,['P','P'])
        self.assertIn('LOCATE(?,',q)

    def test_mongo_detail_nested_and_grid(self):
        row = {'_id':1,'profile':{'active':True,'password':'old-secret'},'count':2}
        out = self.edit(['DOWN',' ','v','RIGHT','+','s','y'],row,None,True)
        self.assertFalse(out['profile']['active'])
        self.assertEqual(out['count'],3)
        self.assertTrue(row['profile']['active'])
        self.assertEqual(self.edit(['F3','a','ENTER','ENTER','x','SAVE','y'],None,None),{'a':'x'})

    def test_persian_json_string(self):
        import json
        row = {'_id':1,'l10n':{'fa':{'title':'old'}}}
        title = '\u0641\u0631\u0645 \u0645\u06cc\u200c\u0631\u0648\u0645'
        out = self.edit(['DOWN','ENTER','\x15',*title,'LEFT','RIGHT','SAVE','y'],row,None,True)
        self.assertEqual(json.loads(json.dumps(out)),{'l10n':{'fa':{'title':title}}})
        self.assertEqual(row['l10n']['fa']['title'],'old')
        self.assertEqual(self.edit(['ENTER','\x15',*title,'SAVE','y'],
                                   {'name':'old'},[column('name','varchar(128)')]),{'name':title})

    def test_mongo_datetime(self):
        row = {'_id':1,'created':datetime(2026,1,1)}
        out = self.edit(['c','RIGHT','ENTER','ENTER','s','y'],row,None)
        self.assertEqual(out['created'].day,2)
