# SPDX-License-Identifier: GPL-3.0-only
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,MagicMock,patch
import runtime
import db_access
import db_tools
import db_client


class BackupTests(unittest.TestCase):
    def test_full_dump(self):
        c = dict(host='127.0.0.1',port=27017,user='ops',auth='admin',engine='mongodb',tls=False)
        with (tempfile.TemporaryDirectory() as tmp,patch('db_core.connect') as connect,
              patch.object(db_tools,'protect'),patch.object(db_tools,'mongo_binary',return_value='mongodump'),
              patch.object(db_client,'receipt'),patch.object(db_client,'notice'),
              patch.object(db_tools.subprocess,'run') as run):
            root = Path(tmp).resolve()
            def dump(args,**opts):
                self.assertNotIn('dummy-secret',str(args))
                path = Path(next(a[6:] for a in args if a.startswith('--out=')))
                for db in ('admin','test'):
                    (path/db).mkdir(parents=True)
                    (path/db/'sample.bson.gz').write_bytes(b'fixture')
                (path/'admin'/'system.users.bson.gz').write_bytes(b'fixture')
                return Mock(returncode=0)
            run.side_effect = dump
            app = Mock()
            inventory = [dict(name=n) for n in ('local','admin','test','missing')]
            connect.return_value.db.admin.command.return_value = dict(databases=inventory)
            app.ask.side_effect = ['y',str(root),'qa','BACKUP']*2
            with self.assertRaisesRegex(ValueError,'Incomplete'):
                db_tools.backup_all(app,c,'dummy-secret')
            self.assertEqual(list(root.iterdir()),[])
            inventory.pop()
            self.assertTrue(db_tools.backup_all(app,c,'dummy-secret'))
            bundle, = root.iterdir()
            self.assertEqual(len(list(bundle.iterdir())),2)
            for d in bundle.iterdir():
                self.assertRegex(d.name,r'^(admin|test)-qa-127[.]0[.]0[.]1-[0-9]{14}-[0-9]{13}$')
                self.assertTrue((d/d.name.split('-')[0]/'sample.bson.gz').exists())
            self.assertFalse(list(root.rglob('login.yml')))

    def test_backup_cancel(self):
        app = Mock()
        app.ask.side_effect = ['','n','y','y','n','y','y']
        with patch.object(db_tools,'backup_all',side_effect=[False,True,True]) as backup:
            self.assertTrue(db_tools.before_change(app))
            self.assertTrue(db_tools.before_change(app))
            backup.assert_not_called()
            self.assertFalse(db_tools.before_change(app))
            self.assertFalse(db_tools.before_change(app))
            self.assertTrue(db_tools.before_change(app))

    def test_existing_admin_grants_without_backup_prompt(self):
        class Denied(Exception):
            code = 13
        driver = MagicMock()
        command = driver.MongoClient.return_value.__enter__.return_value.admin.command
        grant = dict(role='readWrite',db='test')
        info = dict(authInfo=dict(authenticatedUsers=[dict(user='admin',db='admin')],
                    authenticatedUserRoles=[dict(role='userAdminAnyDatabase',db='admin')]))
        errors = Mock(OperationFailure=Denied,PyMongoError=Denied)
        with (patch.dict(sys.modules,{'pymongo':driver,'pymongo.errors':errors}),
              patch('db_listener.auth_endpoint',return_value=('127.0.0.1',27017)),
              patch('db_listener.ensure_running',return_value=True),patch('mongo_tls.managed',return_value={}),
              patch.object(db_client,'drivers',return_value=True),patch.object(db_client,'receipt'),
              patch.object(db_client,'notice'),patch.object(db_access.subprocess,'run') as run):
            for decision in ('','y'):
                command.reset_mock()
                command.side_effect = [Denied(),info,{},dict(users=[dict(roles=[grant])])]
                app = Mock()
                app.ask.side_effect = ['n','y','admin','dummy','d','test',decision]
                db_access.secure(app,'mongodb')
                self.assertEqual(command.call_count,4 if decision else 2)
                if decision:
                    self.assertEqual(command.call_args_list[2].args[0],dict(grantRolesToUser='admin',roles=[grant]))
                run.assert_not_called()

    def test_install_and_resume(self):
        with (patch.object(db_tools.sys,'platform','linux'),
              patch.object(db_tools.os,'geteuid',return_value=1000,create=True),
              patch.object(db_tools.shutil,'which',return_value='/usr/bin/apt-get'),
              patch.object(db_tools,'mongo_binary',side_effect=[None,'/usr/bin/mongodump']),
              patch.object(db_tools.subprocess,'run',return_value=Mock(returncode=0,stdout='plan')) as run,
              patch.object(db_tools,'reviewed',return_value=True) as review):
            app = Mock()
            self.assertEqual(db_tools.ensure_tools(app,'mongodump'),'/usr/bin/mongodump')
            self.assertIn('--simulate',run.call_args.args[0])
            review.assert_called_once_with(app,['/usr/bin/sudo','--','/usr/bin/apt-get','--no-remove',
                                                'install','mongodb-database-tools'])

    def test_cancel_blocks_backup(self):
        app = Mock()
        app.ask.return_value = 'y'
        with (patch.object(db_tools,'mongo_binary',return_value=None),
              patch.object(db_tools,'install_tools',return_value=False),
              patch('db_core.connect') as connect):
            self.assertFalse(db_tools.before_change(app,dict(engine='mongodb')))
            connect.assert_not_called()

    def test_recheck_both_tools(self):
        with (patch.object(db_tools,'mongo_binary',side_effect=['dump',None,'dump',None]),
              patch.object(db_tools,'install_tools',return_value=True)):
            with self.assertRaisesRegex(ValueError,'still unavailable'):
                db_tools.ensure_tools(Mock())

    def test_version_probe(self):
        with (patch.object(db_tools.shutil,'which',return_value=str(Path(sys.executable).resolve())),
              patch.object(db_tools.subprocess,'run') as run):
            run.return_value = Mock(returncode=0,stdout=b'mongodump version: 100.12.0')
            self.assertTrue(db_tools.mongo_binary('mongodump'))
            run.return_value = Mock(returncode=0,stdout=b'mongodump version: 100.2.0')
            self.assertIsNone(db_tools.mongo_binary('mongodump'))
