# SPDX-License-Identifier: GPL-3.0-only
import json
import unittest
from unittest.mock import Mock,MagicMock,patch

import runtime
import db_client as client
import db_core as core
import db_workbench as w


class Workbench(unittest.TestCase):
    def setUp(self):
        self.c = dict(engine='mysql',host='localhost',port=3306,user='alice')
        self.app = Mock()
        self.session = MagicMock()
        self.meta = [dict(COLUMN_NAME=k,COLUMN_KEY='PRI' if k!='v' else '',EXTRA='') for k in ('a','b','v')]
        self.session.metadata.return_value = self.meta
        self.row = dict(a=4,b=7,v=None)
        self.view = core.View(('a','v'),(('v','=',"x'; --"),('a','>',1)),'OR','',(('a','DESC'),))

    def test_bound_writes(self):
        for op in ('INSERT','UPDATE','DELETE'):
            query,args = w.sql_plan(op,'db','t',self.meta,self.row,{} if op=='DELETE' else {'v':"x'; --"})
            self.assertNotIn("x';",query)
            self.assertEqual(query.count('?'),len(args))
            if op!='INSERT':
                self.assertTrue(query.endswith('LIMIT 1'))
                self.assertEqual(args[-3:],(4,7,None))

    def test_no_key_or_bad_column(self):
        for meta,changes in [(self.meta,{'z':2}),(self.meta,{'a':4}),(self.meta[2:],{'v':1})]:
            with self.assertRaises(ValueError):
                w.sql_plan('UPDATE','db','t',meta,self.row,changes)

    def test_cancel_delete(self):
        self.app.ask.return_value = ''
        with patch.object(client,'notice'):
            self.assertFalse(w.mutate(self.app,self.c,self.session,'db','t','DELETE',self.row))
        self.session.db.cursor.assert_not_called()

    def test_builder(self):
        sql = w.build(True,'db','a?b',self.view,['a'],22)
        self.assertNotIn("x';",sql)
        self.assertIn(' OR ',sql)
        self.assertIn('ORDER BY \u0060a\u0060 DESC',sql)
        self.assertIn('LIMIT 22;',sql)
        mongo = json.loads(w.build(False,'db','t',self.view,['a'],22)[:-1])
        self.assertIn('$or',mongo['filter']['$and'][0])
        self.assertEqual(mongo['projection'],{'a':1,'_id':0})
        self.assertEqual(mongo['sort'],{'a':-1})

    def test_ai_does_not_execute_or_send_rows(self):
        ai = Mock()
        ai.run.return_value = 'SELECT a FROM t;'
        self.app.ask.side_effect = ['list ids','y']
        with patch.dict('sys.modules',{'skill_ai':ai}),patch.object(client,'notice'):
            text = w.draft(self.app,self.c,self.session,'db','t',self.view,'A')
        self.assertEqual(text,ai.run.return_value)
        self.assertNotIn("x';",str(ai.run.call_args))
        self.assertNotIn('alice',str(ai.run.call_args))
        self.session.run.assert_not_called()

    def test_editor_keeps_draft_and_requires_run(self):
        self.app.ask.side_effect = ['G','P']
        with patch.object(client.text_editor,'code_view',side_effect=['SAVE','SAVE','']) as screen, \
             patch.object(core,'connect',return_value=self.session),patch.object(w,'draft',return_value='SELECT 2;'):
            client.editor(self.app,self.c,'dummy','db','t','SELECT 1;')
        self.assertEqual([call.args[2].text for call in screen.call_args_list],['SELECT 1;','SELECT 2;','SELECT 1;'])
        self.session.run.assert_not_called()

    def test_documents(self):
        self.c.update(engine='mongodb')
        def edit(title,name,buf,**kwargs):
            buf.text = '{"title":"new"}'
            return 'SAVE'
        self.app.ask.return_value = 'y'
        with patch.dict('sys.modules',{'bson':Mock(json_util=json)}),patch.object(client,'notice'), \
             patch.object(client,'receipt'),patch.object(client.text_editor,'code_view',side_effect=edit):
            for op in ('INSERT','UPDATE','DELETE'):
                w.mutate(self.app,self.c,self.session,'db','t',op,{'_id':12})
        coll = self.session.db['db']['t']
        coll.insert_one.assert_called_once_with({'title':'new'})
        self.assertEqual(coll.update_one.call_args.args[1],{'$set':{'title':'new'}})
        self.assertIn('$expr',coll.delete_one.call_args.args[0])

    def test_create_only(self):
        text = 'db.createUser({user: "demo", pwd: "ignored",\n roles: [{ role: "readWrite", db: "old" }] })\ndb.dropUser("demo")'
        self.app.ask.side_effect = ['admin','new','y','fresh','fresh']
        with patch.object(w.files,'choose',return_value='user.txt'),patch.object(w.files,'read',return_value=text), \
             patch.object(client,'notice') as notice,patch.object(client,'receipt'):
            w.create_from_file(self.app,self.c,self.session)
        self.session.db['admin'].command.assert_called_once_with(
            {'createUser':'demo','pwd':'fresh','roles':[{'role':'readWrite','db':'new'}]})
        self.assertNotIn('fresh',str(notice.call_args_list))
        self.assertNotIn('ignored',str(notice.call_args_list))


    def test_grid_shortcuts(self):
        self.session.databases.return_value = ['db']
        self.session.objects.return_value = ['t']
        self.session.fields.return_value = ('a','b','v')
        self.session.page.return_value = [self.row]
        keys = ['ENTER','ENTER','I','U','D','G','A','B','B','B']
        with patch.object(client,'key_frame',side_effect=keys),patch.object(w,'mutate') as change, \
             patch.object(w,'draft',return_value='SELECT 1;') as draft,patch.object(client,'editor') as editor:
            client.browse(self.app,self.c,'dummy',self.session)
        self.assertEqual([call.args[-2] for call in change.call_args_list],['INSERT','UPDATE','DELETE'])
        self.assertEqual([call.args[-1] for call in draft.call_args_list],['G','A'])
        self.assertEqual(editor.call_count,2)
