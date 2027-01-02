# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests. All database operations use mocks."""
import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock,Mock,patch
import runtime
import db_files
import db_tools


class FolderRestore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()/'demo-local-localhost-20270101020126-1798786886602'
        (self.root/'forms').mkdir(parents=True)
        self.file = self.root/'forms'/'form.json'
        self.file.write_text('{"_id":1,"title":"data"}')
        self.session = MagicMock()
        self.client = self.session.db
        self.client.list_database_names.return_value = []
        self.db = self.client['demo']
        self.previous = [dict(name='forms',type='collection',info=dict(uuid=1))]
        self.db.list_collections.return_value = self.previous
        self.app = Mock()
        self.c = dict(host='localhost',port=27017,engine='mongodb')
        for ctx in (patch('db_client.notice'),patch('db_client.receipt'),
                    patch.dict(sys.modules,{'bson':Mock(BSON=Mock(encode=json.dumps),json_util=json),
                                            'bson.regex':Mock(Regex=type('Regex',(),{}))})):
            ctx.start()
            self.addCleanup(ctx.stop)

    def restore(self,*answers):
        self.app.ask.side_effect = [str(self.root),'demo',*answers]
        return db_files.restore_folder(self.app,self.c,'dummy',self.session)

    def test_new(self):
        self.db.list_collections.return_value = []
        with patch.object(db_tools,'recovery_archive') as backup:
            self.assertEqual(self.restore('NEW demo'),'demo')
            backup.assert_not_called()
        self.assertEqual(self.app.ask.call_args.kwargs['suggest'],'NEW demo')
        self.assertEqual(self.app.ask.call_args_list[1].kwargs['default'],'demo')
        self.db.create_collection.assert_called_once_with('forms')
        self.db['forms'].insert_many.assert_called_once_with([{'_id':1,'title':'data'}],ordered=True)

    def test_merge(self):
        with patch.object(db_tools,'recovery_archive',return_value='saved') as backup:
            self.restore('m','MERGE demo')
            backup.assert_called_once()
        self.client.drop_database.assert_not_called()
        self.db['forms'].update_one.assert_called_once_with({'_id':{'$eq':1}},{'$set':{'title':'data'}},upsert=True)

    def test_replace(self):
        with patch.object(db_tools,'recovery_archive',return_value='saved') as backup:
            self.restore('r','DROP demo')
            backup.assert_called_once()
        self.client.drop_database.assert_called_once_with('demo')
        self.db.create_collection.assert_called_once_with('forms')

    def test_cancellation_and_changes(self):
        with patch.object(db_tools,'recovery_archive',side_effect=[None,None,'saved','saved']):
            self.restore('r')
            self.restore('m')
            self.restore('r','DROP wrong')
            self.db.list_collections.side_effect = [self.previous,[]]
            with self.assertRaisesRegex(ValueError,'changed'):
                self.restore('r','DROP demo')
        self.client.drop_database.assert_not_called()
        self.db['forms'].update_one.assert_not_called()
        self.db.create_collection.assert_not_called()

    def test_duplicate(self):
        self.file.write_text('[{"_id":1},{"_id":1}]')
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            self.restore()
        self.db.list_collections.assert_not_called()

    def test_archive_corrupt(self):
        with patch.object(db_tools,'transfer',return_value=self.file):
            with self.assertRaises(gzip.BadGzipFile):
                self.restore('r')
            self.client.drop_database.assert_not_called()

    def test_denied_inventory_retains_stage(self):
        class Denied(Exception):
            code = 13
        self.db.list_collections.side_effect = Denied('sensitive driver payload')
        with self.assertRaises(db_files.RestoreDenied) as caught:
            self.restore()
        self.assertEqual(caught.exception.operation,'listCollections')
        self.assertEqual(caught.exception.database,'demo')
        self.client.drop_database.assert_not_called()
        self.db.create_collection.assert_not_called()


class RestoreAssistant(unittest.TestCase):
    def test_handoff(self):
        import db_client
        app = Mock(slug='mongodb')
        error = db_files.RestoreDenied('private-db','listCollections')
        with (patch.object(db_client,'receipt') as receipt,
              patch.object(db_client.ui,'VT',True),patch.object(db_client.ui,'frame'),
              patch.object(db_client.ui,'screen'),patch.object(db_client.ui,'key',side_effect=['A','Q']),
              patch('skill_ai.help_session') as ask):
            db_client.permission_denied(app,error,'restore','admin')
            receipt.assert_called_once_with(app,'restore-listcollections-denied-13',False)
            evidence = ask.call_args.kwargs['evidence']
            self.assertIn('listCollections',evidence)
            self.assertIn('readWrite',evidence)
            self.assertNotIn('private-db',evidence)
