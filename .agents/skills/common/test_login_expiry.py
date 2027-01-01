# SPDX-License-Identifier: GPL-3.0-only
import io
import os
import secrets
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

import skill_vault as v


class LoginTests(unittest.TestCase):
    def test_calendar(self):
        today = date(2028,1,31)
        for keys, expected in [
                ([''],date(2028,2,29)), (['Y'],date(2029,1,31)),
                (['C','N','5'],date(2028,3,5)), (['C','B','X'],None),
                (['2029-02-01','2028-01-31','2028-02-30','2028-07-10'],date(2028,7,10))]:
            self.assertEqual(v.expiration(Mock(side_effect=keys),today),expected)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        records = {}
        def backend(data,scope,decrypt=False):
            if decrypt:
                return records[scope,data]
            key = secrets.token_bytes(32)
            records[scope,key] = data
            return key
        for mock in (patch.object(Path,'home',return_value=Path(tmp.name).resolve()),
                     patch.object(v,'crypt',backend),patch.dict(os.environ,SKILL_NO_VAULT='0'),
                     patch.object(sys.stdin,'isatty',return_value=True),
                     patch.object(sys.stdout,'isatty',return_value=True)):
            mock.start()
            self.addCleanup(mock.stop)

    def test_expired_and_legacy(self):
        item = v.Vault('test','demo')
        self.assertEqual(item.status(),'Sign in')
        item.write('a','dummy')
        self.assertEqual(item.status(),'Encrypted to '+str(item.expires))
        self.assertEqual(item.read(),('a','dummy'))
        expiry = item.expires
        class Later(date):
            @classmethod
            def today(cls):
                return expiry
        with patch.object(v,'date',Later),self.assertRaises(v.Expired):
            item.read()
        with patch.object(v,'date',Later):
            self.assertEqual(item.status(),'Expired')
            self.assertIsNone(item.expires)
        item.path.write_bytes(v.crypt(b'["a","legacy"]',item.scope))
        with self.assertRaises(v.Expired):
            item.read()

    def test_ssh_handoff(self):
        item = v.Vault('SSH password',['host',22,'operator'])
        with patch('builtins.input',side_effect=['y','','y','','','F']), \
                patch('getpass.getpass',return_value='fake-credential') as entry:
            with v.ssh_login('host','22','operator'):
                pass
            self.assertFalse(item.path.exists())
            with v.ssh_login('host','22','operator'):
                env = v.ssh_options()['env']
                script = Path(env['SSH_ASKPASS'])
                self.assertNotIn('fake-credential',script.read_text())
                self.assertNotIn('fake-credential',str(env))
                self.assertEqual(env['SSH_ASKPASS_REQUIRE'],'force')
                self.assertIn('-oStrictHostKeyChecking=yes',v.password_command(['ssh']))
                self.assertFalse(item.path.exists())
                v.ssh_verified()
            self.assertFalse(script.exists())
            self.assertEqual(v.ssh_options(),{})
            self.assertEqual(item.read(),('operator','fake-credential'))
            self.assertFalse(v.Vault('SSH password',['host',2222,'operator']).path.exists())
            with v.ssh_login('host','22','operator'):
                self.assertTrue(v.ssh_options())
            self.assertEqual(entry.call_count,2)
            with self.assertRaises(ValueError),v.ssh_login('host','22','operator'):
                pass
            self.assertFalse(item.path.exists())

    def test_askpass_rejects_non_password_prompts(self):
        with patch.object(sys.stdout,'isatty',return_value=False):
            self.assertEqual(v.answer_password('scope','.', 'Passphrase for key:'),1)
            self.assertEqual(v.answer_password('scope','.', 'Continue connecting?'),1)
