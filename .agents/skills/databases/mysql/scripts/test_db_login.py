# SPDX-License-Identifier: GPL-3.0-only
"""Exercise database sign-in across independent UI instances and simulated expiry."""
import os
import sys
import json
from datetime import date
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import Mock,patch

import runtime
import db_client as client
import skill_vault as vault


class Login(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        records = {}
        def backend(data,scope,decrypt=False):
            if decrypt:
                return records[scope,data]
            key = secrets.token_bytes(32)
            records[scope,key] = data
            return key
        for p in (patch.dict(sys.modules,{'mongo_check':Mock(preflight=Mock(return_value=True))}),
                  patch.object(Path,'home',return_value=self.root),patch.dict(os.environ,SKILL_NO_VAULT='0'),
                  patch.object(vault,'crypt',backend),patch.object(client,'drivers',return_value=True),
                  patch.object(client,'notice'),patch.object(client,'receipt'),patch.object(client,'browse'),
                  patch.object(client,'key_frame',return_value='ENTER'),patch.object(client.core,'connect')):
            p.start()
            self.addCleanup(p.stop)

    def login(self,answers):
        ui = client.ui.Defaults('mongodb')
        ui.ask = Mock(side_effect=answers)
        client.client(ui,'mongodb')
        return ui

    def test_restart_expiry(self):
        app = self.login(['db.example.com','27017','demo-account','admin','','','sample-password','y',''])
        for path in self.root.rglob('*'):
            if path.is_file():
                for value in (b'demo-account',b'sample-password'):
                    self.assertNotIn(value,path.read_bytes())
        stored = app.data['database_profile']
        rows = client.connection_rows([stored])
        self.assertIn('Encrypted to',next(iter(rows)))
        reopened = self.login([])
        reopened.ask.assert_not_called()
        self.assertEqual(client.core.connect.call_args.args[0]['user'],'demo-account')
        self.assertEqual(client.core.connect.call_args.args[1],'sample-password')
        expiry = vault.month_after(date.today(),1)
        class Later(date):
            @classmethod
            def today(cls):
                return expiry
        with patch.object(vault,'date',Later):
            self.assertIn('Expired',next(iter(client.connection_rows([stored]))))
            client.core.connect.reset_mock()
            self.login(['-'])
            client.core.connect.assert_not_called()

    def test_migrate_legacy(self):
        old = client.core.profile('mongodb','db.example.com',27017,'demo-account','admin',True)
        app = client.ui.Defaults('mongodb')
        app.remember('database_profile',old)
        original = vault.Vault('Database login',old)
        original.write('demo-account','sample-password')
        out = self.login([])
        new = vault.Vault('Database login',out.data['database_profile'])
        self.assertEqual(new.read(),('demo-account','sample-password'))
        self.assertEqual(new.expires,original.expires)
        self.assertNotIn('demo-account',json.dumps(out.data))
        self.assertFalse(original.path.exists())

    def test_backend_error(self):
        with patch.object(vault,'crypt',side_effect=OSError):
            app = self.login(['db.example.com','27017','demo-account','admin','','','sample-password','y',''])
        self.assertNotIn('demo-account',json.dumps(app.data))
        self.assertIn('Sign in',next(iter(client.connection_rows(app.data['database_connections']))))
        self.assertEqual(client.notice.call_args.args[0],'Login not saved')
