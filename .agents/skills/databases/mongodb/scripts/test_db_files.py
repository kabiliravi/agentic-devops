# SPDX-License-Identifier: GPL-3.0-only
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import runtime
import db_files as files
import db_client as client
import db_core as core
import target


class BrowserFiles(unittest.TestCase):
    def test_local_first_even_with_resume(self):
        browser = Mock()
        out = io.StringIO()
        with redirect_stdout(out), patch.object(target,'saved_target',return_value={'mode':'L'}), \
             patch.object(sys,'argv',['cli.py']), patch('builtins.input',side_effect=['J','X']), \
             patch.object(sys.stdin,'isatty',return_value=False):
            target.select_target(__file__,Mock(),browser=browser)
        browser.assert_called_once()
        self.assertLess(out.getvalue().index('[J]'),out.getvalue().index('[R]'))

    def test_sql_file_and_history(self):
        with tempfile.TemporaryDirectory() as root:
            app = Mock(data={})
            app.remember.side_effect = app.data.__setitem__
            app.ask.side_effect = [str(Path(root).resolve()),'report','../escape.sql']
            path = files.choose(app,None,'.sql',True)
            files.save(path,['SELECT 1;\nSELECT 2;'])
            first = lambda app,title,items: ('ENTER',items[0])
            self.assertEqual(files.read(files.choose(app,first,'.sql')),'SELECT 1;\nSELECT 2;')
            with self.assertRaises(ValueError):
                files.save(path,['replace'])
            with self.assertRaises(ValueError):
                files.choose(app,first,'.sql',True)

    def test_preset(self):
        view = core.View(('a',),(('a','=',2),),'OR','abc',(('a','DESC'),))
        self.assertEqual(files.restore(files.preset(view),view.fields),view)
        with self.assertRaises(ValueError):
            files.restore(files.preset(view),('other',))

    def test_upsert(self):
        col = Mock()
        col.update_one.return_value = Mock(matched_count=1,modified_count=1,upserted_id=None)
        with patch.dict(sys.modules,{'bson':Mock(BSON=Mock(encode=lambda d:b'x')),'bson.regex':Mock(Regex=bytes)}):
            files.apply_documents(col,[{'_id':1,'x':2},{'x':3}])
            col.update_one.assert_called_once_with({'_id':{'$eq':1}},{'$set':{'x':2}},upsert=True)
            col.insert_one.assert_called_once_with({'x':3})
            with self.assertRaises(ValueError):
                files.apply_documents(col,[{'x':1},{'_id':{'$gt':0}}])
            col.insert_one.assert_called_once()

    def test_srv(self):
        host = 'mongodb+srv://cluster.example.com'
        config = core.profile('mongodb',host,27017,'user','admin',True)
        driver = Mock()
        with patch.dict(sys.modules,{'pymongo':driver}):
            core.connect(config,'dummy')
        self.assertNotIn('port',driver.MongoClient.call_args.kwargs)
        with self.assertRaises(ValueError):
            core.profile('mongodb',host+'?tls=false',27017,'user','admin',True)

    def test_blank_user_keeps_endpoint_without_login(self):
        app = Mock(data={})
        app.remember.side_effect = app.data.__setitem__
        app.ask.side_effect = ['db.example.com','27017','','-']
        with patch.object(core,'connect') as connect:
            with patch.object(client,'drivers',return_value=True):
                client.client(app,'mongodb')
            connect.assert_not_called()
        self.assertEqual(app.data,{'database_endpoint':{'host':'db.example.com','port':27017}})

    def test_explorer_omits_accounts_and_selects_second(self):
        first = core.profile('mongodb','localhost',27017,'private-user','admin',False)
        second = dict(first,host='db.example.com',tls=True)
        app = Mock(data={'database_connections':[first,second]})
        rows = list(client.connection_rows([first,second]))
        self.assertNotIn('private-user',str(rows))
        self.assertIn('mongodb://db.example.com:27017',rows[1])
        with patch.object(client,'pick',return_value=('ENTER',rows[1])):
            self.assertEqual(client.explorer(app,'mongodb'),(second,False))

    def test_explicit_local_mongo(self):
        driver = Mock()
        config = core.profile('mongodb','127.0.0.1',27017,'','admin',False)
        with patch.dict(sys.modules,{'pymongo':driver}):
            core.connect(config,None)
        self.assertNotIn('username',driver.MongoClient.call_args.kwargs)
        self.assertNotIn('password',driver.MongoClient.call_args.kwargs)
        driver.MongoClient.return_value.list_database_names.assert_called_once()
        with self.assertRaises(ValueError):
            core.profile('mongodb','db.example.com',27017,'','admin',True)
