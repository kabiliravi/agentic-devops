# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
import tempfile
import linux_mongo as linux
import preflight

EMPTY = (None, None, False, False, False, 'missing')
READY = ('mongod', 'mongosh', True, True, True, 'active')
DEBIAN = dict(ID='debian', VERSION_ID='13', PRETTY_NAME='Debian 13')


class LinuxTests(TestCase):
    def test_linux_dispatch(self):
        with (patch('platform.system',return_value='Linux'),
              patch.object(linux,'inventory',return_value=READY),
              patch.object(linux,'setup') as setup):
            ui = Mock(data={})
            preflight.setup(ui)
            setup.assert_called_once_with(ui,READY)

    def test_discovery(self):
        with (patch('platform.freedesktop_os_release',return_value=DEBIAN),
              patch('shutil.which',return_value=None),
              patch('socket.socket') as sock):
            sock.return_value.__enter__.return_value.connect_ex.return_value = 111
            self.assertEqual(linux.inventory()[-1],'unknown')

    def test_existing_states(self):
        self.assertIsNone(linux.plan(READY))
        self.assertEqual(linux.plan(('mongod','mongosh',False,False,False,'inactive')),'start')
        self.assertEqual(linux.plan(('mongod',None,True,True,False,'active')),'shell')
        with self.assertRaises(ValueError):
            linux.plan((None,'mongosh',False,True,False,'missing'))

    def test_signed_package_review(self):
        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(linux,'KEY',Path(tmp)/'key'),
              patch.object(linux,'SOURCE',Path(tmp)/'source'),
              patch.object(linux,'query',return_value=(0,'mongodb-org-server | 9.0.4 | https://repo.mongodb.org/apt/debian trixie/mongodb-org/9.0/main amd64 Packages')),
              patch.object(linux,'run') as run,
              patch('builtins.input',side_effect=['','INSTALL'])):
            linux.KEY.touch()
            linux.SOURCE.write_text(linux.REPO)
            self.assertFalse(linux.packages(False))
            self.assertIn('--simulate',run.call_args.args)
            self.assertTrue(linux.packages(False))
            self.assertIn('mongodb-org-server=9.0.4',run.call_args.args)

    def test_debian_setup(self):
        with (patch('platform.freedesktop_os_release',return_value=DEBIAN),
              patch('platform.machine',return_value='x86_64'),
              patch.object(linux.os,'geteuid',create=True,return_value=0),
              patch.object(Path,'exists',return_value=False),
              patch.object(Path,'read_text',return_value='flags avx'),
              patch('builtins.input',side_effect=['','APPLY']),
              patch.object(linux,'inventory',side_effect=[EMPTY,READY]),
              patch.object(linux,'packages',return_value=True) as packages,
              patch.object(linux,'run') as run):
            ui=Mock()
            linux.setup(ui,EMPTY)
            packages.assert_not_called()
            linux.setup(ui,EMPTY)
            run.assert_called_with('/usr/bin/systemctl','start','mongod.service')
            ui.remember.assert_called_with('pending',False)
