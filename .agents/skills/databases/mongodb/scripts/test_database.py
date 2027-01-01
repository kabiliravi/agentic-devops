# SPDX-License-Identifier: GPL-3.0-only
"""Offline database integration checks. Never connect to external hosts."""
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import Mock,patch

import runtime
import db_core as core
import db_client as client
import db_tools as tools


class DatabaseTests(unittest.TestCase):
    def test_query_binding_and_multiple_conditions(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.create_function('LOCATE',2,lambda needle,haystack: haystack.find(needle)+1)
        db.execute('create table records (name text, score int)')
        payload = "O'Brien'; --"
        db.executemany('insert into records values (?,?)',[(payload,3),('Joe',2),('John',4)])
        view = core.View(('name','score'),(('name','=',payload),('score','>',3)),
                         'OR','',(('score','DESC'),('name','ASC')))
        suffix,values = view.sql()
        self.assertNotIn(payload,suffix)
        self.assertEqual(db.execute('select * from records'+suffix,values).fetchall(),[('John',4),(payload,3)])
        query,params = core.View(('name','score'),(('score','>=',3),),'AND','Jo').sql()
        self.assertEqual(db.execute('select name from records'+query,params).fetchall(),[('John',)])

    def test_reject_fragments(self):
        for key,op,value in [('unlisted','=',3),('name','raw',3),('name','=',{'$ne':1})]:
            with self.assertRaises(ValueError):
                core.View(('name',),((key,op,value),))
        with self.assertRaises(ValueError):
            core.View(('name',),sort=(('name','DESC LIMIT 1'),))
        with self.assertRaises(ValueError):
            core.View(('$where',)).mongo()
        self.assertEqual(core.ident('a\x60b'),'\x60a\x60\x60b\x60')

    def test_mysql_uses_prepared_cursor(self):
        conn = Mock()
        cur = conn.cursor.return_value
        cur.fetchall.return_value = [(2,)]
        cur.column_names = ('id',)
        db = core.MySQL(conn)
        self.assertEqual(db.page('test','things',core.View(('id',)),12,12),[{'id':2}])
        conn.cursor.assert_called_once_with(prepared=True)
        self.assertEqual(cur.execute.call_args.args[1],(13,12))

    def test_sql_editor_hands_batch_to_connector(self):
        sql = "SELECT 'a;b';\nSELECT 2;"
        conn = Mock()
        cur = conn.cursor.return_value
        cur.with_rows = False
        cur.nextset.side_effect = [True,None]
        show = Mock()
        core.MySQL(conn).run('demo',sql,show)
        cur.execute.assert_called_once_with(sql)
        self.assertEqual(show.call_count,2)

    def test_mongo_filter_and_batches(self):
        query = core.View(('name','age'),(('name','contains','a.*'),('age','>=',22)),'OR').mongo()
        self.assertEqual(query['$and'][0]['$or'][0]['name']['$regex'],r'a\.\*')
        with patch.dict(sys.modules,bson=Mock(json_util=json)):
            self.assertEqual(core.mongo_batch('{"find":"a;b"};\n{"ping":1};'),[{'find':'a;b'},{'ping':1}])
            with self.assertRaises(ValueError):
                core.mongo_batch('{"ping":1} {"ping":2}')

    def test_no_remote_plaintext(self):
        with self.assertRaises(ValueError):
            core.profile('mysql','db.example',3306,'demo','mysql',False)
        with self.assertRaises(ValueError):
            core.profile('mongodb','db/path',27017,'demo','admin',True)

    def test_navigation_and_grid(self):
        app = Mock()
        backend = Mock()
        backend.databases.return_value = ['demo']
        backend.objects.return_value = ['items']
        backend.fields.return_value = ('name',)
        backend.page.return_value = [{'name':str(i)} for i in range(5)]
        app.ask.side_effect = ['sample','ASC']
        c = core.profile('mysql','localhost',3306,'demo','mysql',False)
        keys = ['ENTER','ENTER','PGDN','/','S','ENTER','C','B','B','B']
        with patch.object(client,'key_frame',side_effect=keys), patch.object(client.ui,'size',return_value=(100,4)):
            client.browse(app,c,'dummy',backend)
        calls = backend.page.call_args_list
        self.assertEqual(calls[1].args[3],3)
        self.assertEqual(calls[2].args[2].search,'sample')
        self.assertEqual(calls[3].args[2].sort,(('name','ASC'),))
        self.assertEqual(calls[4].args[2].sort,())

    def test_approval_before_execution(self):
        app = Mock()
        app.ask.return_value = ''
        with patch.object(client.text_editor,'code_view',side_effect=['SAVE','']),patch.object(core,'connect') as conn:
            client.editor(app,core.profile('mysql','localhost',3306,'user','mysql',False),'dummy','db')
            conn.assert_not_called()

    def test_auto_login_no_password_in_defaults(self):
        app = Mock(data={})
        app.remember.side_effect = app.data.__setitem__
        app.ask.side_effect = ['','localhost','3306','dev','n','test-password','y','']
        with patch.object(client,'Vault') as vault,patch.object(core,'connect'),patch.object(client,'receipt'),patch.object(client,'browse'):
            with patch.object(client,'drivers',return_value=True):
                client.client(app,'mysql')
            self.assertNotIn('test-password',repr(app.data))
            self.assertEqual(vault.return_value.write.call_args.args[:2],('dev','test-password'))
            vault.return_value.read.return_value = ('dev','test-password')
            app.ask.reset_mock()
            with patch.object(client,'key_frame',return_value='ENTER'):
                with patch.object(client,'drivers',return_value=True):
                    client.client(app,'mysql')
            app.ask.assert_not_called()

    def test_tab_confirms_only_install(self):
        app = object.__new__(client.ui.UI)
        app.data = {}
        with (patch.object(client.ui,'TTY',True),
              patch.object(client.ui,'key',side_effect=['I','TAB','ENTER']),
              patch.object(tools.shutil,'which',return_value='/bin/tool'),
              patch.object(tools.subprocess,'run') as run,patch.object(client,'receipt'),
              redirect_stdout(io.StringIO())):
            self.assertTrue(tools.reviewed(app,['tool','install']))
            run.assert_called_once()

    def test_debian_without_pip(self):
        with (patch.object(tools.sys,'platform','linux'),
              patch.object(tools.sys,'prefix',sys.base_prefix),
              patch.object(tools.os,'geteuid',return_value=1000,create=True),
              patch.object(tools.shutil,'which',return_value='/bin/tool'),
              patch.object(tools,'module_ready',side_effect=[False,False,True]) as check,
              patch.object(tools,'reviewed',return_value=True) as review):
            self.assertEqual(tools.installer(Mock(),Path('.')),sys.executable)
            self.assertEqual(review.call_args.args[1],['sudo','apt-get','install','--no-remove','python3-pip'])
            self.assertEqual(check.call_args.args,(sys.executable,'pip'))

    def test_missing_pip_cancel(self):
        with (patch.object(tools,'module_ready',side_effect=[False,True]),
              patch.object(tools,'reviewed',return_value=False)):
            self.assertIsNone(tools.installer(Mock(),Path('.')))

    def test_connect_downloads_then_resumes(self):
        import importlib
        for engine in ('mysql','mongodb'):
            with (tempfile.TemporaryDirectory() as tmp,
                  patch.object(Path,'home',return_value=Path(tmp).resolve()),
                  patch.object(tools,'installer',return_value=sys.executable),
                  patch.object(tools,'protect'),patch.object(client.ui,'private',return_value=True),
                  patch.object(client,'client') as login,patch.object(sys,'path',list(sys.path))):
                def install(app,args):
                    self.assertIn(tools.DRIVERS[engine],args)
                    Path(args[args.index('--target')+1]).mkdir()
                    return True
                with (patch.object(tools,'reviewed',side_effect=install),
                      patch.object(importlib,'import_module',side_effect=[ImportError,ImportError,Mock(__version__='9.2.0')])):
                    app = Mock()
                    client.dispatch(app,engine,'B')
                    login.assert_called_once_with(app,engine,False)

    def test_filenames(self):
        now = datetime(2027,1,1,12,34,56,tzinfo=timezone.utc)
        for engine,ext in tools.SUFFIX.items():
            path = tools.destination(Path('.'),engine,'demo','qa',now)
            stem = 'demo-qa-localhost-20270101123456-'+str(int(now.timestamp()*1000))
            self.assertEqual(path,Path(stem+'.sql') if engine=='mysql' else Path(stem)/'demo.archive.gz')
        with self.assertRaises(ValueError):
            tools.destination(Path('.'),'mysql','demo','../oops')

    def test_backup_directory(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tools,'protect') as protect:
            home = Path(tmp).resolve()
            app = Mock()
            with patch.object(Path,'home',return_value=home):
                for engine in ('mongodb','mysql'):
                    app.ask.return_value = ''
                    expected = home/(engine+'-backups')
                    self.assertEqual(tools.backup_directory(app,engine),expected)
                    self.assertEqual(app.ask.call_args.kwargs['default'],str(expected))
                    self.assertEqual(list(expected.iterdir()),[])
            nested = home/'one'/'two'
            app.ask.side_effect = ['relative',str(nested),str(nested)]
            for _ in range(2):
                self.assertEqual(tools.backup_directory(app,'mysql'),nested)
            self.assertEqual(protect.call_count,4)
            app.ask.side_effect = [str(home),'-']
            with patch.object(tools.tempfile,'NamedTemporaryFile',side_effect=PermissionError):
                self.assertIsNone(tools.backup_directory(app,'mongodb'))

    def test_transfer(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tools,'mongo_binary',return_value='tool'), patch.object(tools,'protect'), patch.object(tools.shutil,'which',return_value='tool'),patch.object(client,'notice'),patch.object(client,'receipt'):
            root = Path(tmp).resolve()
            for engine in core.PORTS:
                c = core.profile(engine,'localhost',core.PORTS[engine],'demo','admin',False)
                app = Mock()
                app.ask.side_effect = [str(root),'qa','BACKUP']
                def dump(args,**kw):
                    self.assertNotIn('dummy-secret',repr(args))
                    kw['stdout'].write(b'fixture')
                with patch.object(tools.subprocess,'run',side_effect=dump):
                    tools.transfer(app,c,'dummy-secret','demo',False)
                path = next(root.rglob('*'+tools.SUFFIX[engine]))
                self.assertEqual(path.read_bytes(),b'fixture')
                app.ask.side_effect = [str(path),'RESTORE']
                with patch.object(tools,'recovery_archive',return_value=path),patch.object(tools.subprocess,'run') as restore:
                    tools.transfer(app,c,'dummy-secret','demo',True)
                    self.assertNotIn('dummy-secret',str(restore.call_args.args))

    def test_manifests(self):
        for engine in core.PORTS:
            data = json.loads(tools.manifest(engine,'demo','qa','login'))
            spec = data['items'][1]['spec']
            env = spec['template']['spec']['containers'][0]['env']
            self.assertEqual(env[-1]['valueFrom']['secretKeyRef']['name'],'login')
            self.assertEqual(spec['replicas'],1)
            self.assertEqual(data['items'][0]['spec']['clusterIP'],'None')
        with self.assertRaises(ValueError):
            tools.manifest('mysql','bad name','qa','login')



    def test_database_name_prompt(self):
        app = Mock()
        app.ask.return_value = ''
        self.assertIsNone(client.create_mongo(app,Mock(),None,[]))
        app.ask.assert_called_once_with('Database name')

    def test_create_site(self):
        app,session = Mock(),Mock()
        site = '114f1528-1819-4f08-b216-d6f080a85e8a'
        db = Mock()
        session.db = {site:db}
        with patch.object(client,'notice'),patch.object(client,'receipt'):
            app.ask.side_effect = [site,'document_defs, forms','n']
            self.assertIsNone(client.create_mongo(app,session,None,[]))
            db.command.assert_not_called()
            app.ask.side_effect = [site,'document_defs, forms','y','VERIFIED']
            self.assertEqual(client.create_mongo(app,session,None,[]),site)
            self.assertEqual([call.args[0] for call in db.command.call_args_list],
                             [{'create':'document_defs'},{'create':'forms'}])

    def test_admin_template_review(self):
        app = Mock()
        app.ask.side_effect = ['RUN','n']
        config = core.profile('mongodb','localhost',27017,'tester','admin',False)
        with (patch.object(core,'mongo_batch',return_value=[{'connectionStatus':1}]),
              patch.object(client,'pick',return_value=('ENTER','Connection status')),
              patch.object(client.text_editor,'code_view',return_value='SAVE'),
              patch.object(core,'connect') as connect,patch.object(client,'receipt')):
            client.administer(app,config,'dummy',None,None)
            args = connect.return_value.run.call_args.args
            self.assertEqual(json.loads(args[1].rstrip(';')),{'connectionStatus':1})

if __name__=='__main__':
    unittest.main()
