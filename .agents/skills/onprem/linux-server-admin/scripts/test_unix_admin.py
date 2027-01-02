# SPDX-License-Identifier: GPL-3.0-only
"""Offline checks, no network or host changes."""
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import unix_admin as admin
import unix_services as svc
import webmin_modules as wm
import target


class AdminTests(unittest.TestCase):
    def test_bundle(self):
        with zipfile.ZipFile(io.BytesIO(target.bundle(Path(__file__).resolve().parents[1]))) as data:
            for name in ('unix_admin','unix_services','unix_inventory','webmin_modules'):
                self.assertIn('scripts/'+name+'.py',data.namelist())
            self.assertNotIn('scripts/test_unix_admin.py',data.namelist())
        compile(target.SESSION_RECEIVER,'receiver','exec')

    def test_discovery(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            child = root/'local-mod'
            child.mkdir()
            (child/'module.info').write_text('category=Extras\ndesc=Local module\npassword=unused')
            self.assertEqual(wm.installed(root),[('Extras','Local module','local-mod')])
            self.assertTrue(all(wm.SLUG.fullmatch(r[2]) for r in wm.shortcuts()))

    def test_search(self):
        app = Mock()
        app.menu.side_effect=['N','S','A']
        app.ask.return_value='postfix'
        self.assertEqual(admin.choose(app,'Modules',wm.shortcuts())[2],'postfix')

    def test_addresses(self):
        self.assertEqual(wm.module_url('https://[::1]:10000/proxy','net'),'https://[::1]:10000/proxy/net/')
        for raw in ('http://host','https://a@host','https://host/?q=x','https://host/../x','https://host:70000'):
            with self.assertRaises(ValueError):
                wm.endpoint(raw)
        with self.assertRaises(ValueError):
            wm.module_url('https://localhost','../net')

    @patch('unix_admin.webbrowser.open')
    @patch('unix_admin.modules.probe')
    def test_browser(self,probe,launch):
        app = Mock()
        app.ask.side_effect=['https://host','n','https://host','y','y']
        admin.connect(app)
        probe.assert_not_called()
        probe.return_value=200
        with patch.dict('os.environ',SKILL_REMOTE_STAGE=''):
            admin.connect(app,'net')
        launch.assert_called_once_with('https://host/net/',new=2)

    def test_service_validation(self):
        for name in ('--help','a;id','../../test','a b','*.service'):
            with self.assertRaises(ValueError):
                svc.service(name,'start')
        self.assertTrue(svc.verified('enable','inactive / enabled'))
        self.assertFalse(svc.verified('stop','unknown'))

    @patch('unix_services.service',return_value=['systemctl','start','demo.service'])
    @patch('unix_services.status')
    @patch('unix_services.run')
    def test_service_confirmation(self,run,status,command):
        app = Mock(data={})
        app.remember.side_effect=app.data.__setitem__
        app.ask.side_effect=['','START demo','START demo','START demo']
        status.side_effect=['changed','inactive','active','inactive']
        def start():
            return svc.change(app,'demo','start','inactive')
        start()
        with self.assertRaises(ValueError):
            start()
        run.assert_not_called()
        run.return_value=(0,[])
        self.assertEqual(start(),('active',True))
        self.assertIsNone(app.data['pending'])
        run.side_effect=subprocess.TimeoutExpired('demo',10)
        with self.assertRaises(subprocess.TimeoutExpired):
            start()
        self.assertTrue(app.data['pending'])
        with self.assertRaises(ValueError):
            start()
        self.assertEqual(run.call_count,2)

    def test_backup(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root/'config'
            source.mkdir()
            dest = root/'copies'
            dest.mkdir(mode=0o700)
            with patch.object(svc,'os',wraps=svc.os) as system:
                system.name='posix'
                with patch.object(svc,'private_destination',return_value=True):
                    with self.assertRaises(ValueError):
                        svc.backup(source,source/'sub')
                    with self.assertRaises(KeyError):
                        svc.backup(source,dest)
                    self.assertFalse(list(dest.iterdir()))
                    (source/'miniserv.conf').write_text('port=10000')
                    (root/'.git').mkdir()
                    with self.assertRaises(ValueError):
                        svc.backup(source,dest)
                    (root/'.git').rmdir()
                    archive = svc.backup(source,dest)
                    self.assertGreater(archive.stat().st_size,0)
