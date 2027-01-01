# SPDX-License-Identifier: GPL-3.0-only
import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import git_credentials as cred
import git_ops
import provider_access as access
from forge_providers import PROVIDERS

URL = 'https://github.com/team/project.git'


class AccessTests(unittest.TestCase):
    def test_encryption_probe_fails_closed(self):
        with patch.object(cred,'crypt',side_effect=OSError('unsupported')):
            self.assertFalse(cred.available('github.com'))
        with patch.object(cred,'crypt',side_effect=lambda data,*args:data):
            self.assertFalse(cred.available('github.com'))

    def test_providers_verify_before_save(self):
        for cls in PROVIDERS:
            api = cls()
            api.get = Mock(return_value=({'username':'operator'},None))
            ui = Mock(data={})
            ui.ask.side_effect = (['email@example.org'] if cls.name=='Bitbucket' else []) + ['test-secret','SAVE','']
            with patch.object(access,'page'), patch.object(cred,'save') as save, redirect_stdout(io.StringIO()) as out:
                access.token_setup(ui,api)
            api.get.assert_called_once_with('/user')
            save.assert_called_once_with(api.site,'email@example.org' if api.name=='Bitbucket' else 'operator','test-secret',unittest.mock.ANY)
            self.assertTrue(ui.ask.call_args_list[-3].kwargs['secret'])
            self.assertNotIn('test-secret',out.getvalue()+str(ui.data))

    def test_failed_verification_or_decline(self):
        api = PROVIDERS[0]()
        ui = Mock()
        ui.ask.side_effect = ['test-secret','test-secret','']
        api.get = Mock(side_effect=[ValueError('denied'),({'login':'dev'},None)])
        with patch.object(access,'page'), patch.object(cred,'save') as save:
            with self.assertRaises(ValueError):
                access.token_setup(ui,api)
            access.token_setup(ui,api)
            save.assert_not_called()

    def test_no_plaintext_fallback(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path,'home',return_value=Path(tmp).resolve()), \
                patch('skill_vault.crypt',side_effect=OSError('unsupported')):
            with self.assertRaises((OSError,subprocess.SubprocessError)):
                cred.save('github.com','user','test-secret')
            self.assertFalse(cred.vault('github.com').path.exists())

    def test_helper_restricts_host_and_protocol(self):
        with patch.object(cred,'stored',return_value=('user','test-secret')) as read:
            for op,proto,host in [('get','https','github.com.example'),('get','http','github.com'),
                                  ('get','https','gitlab.com'),('store','https','github.com')]:
                out = io.StringIO()
                cred.respond('github.com',op,io.StringIO(f'protocol={proto}\nhost={host}\n\n'),out)
                self.assertFalse(out.getvalue())
            read.assert_not_called()
            out = io.StringIO()
            cred.respond('bitbucket.org','get',io.StringIO('protocol=https\nhost=bitbucket.org\n\n'),out)
            self.assertIn('username=x-bitbucket-api-token-auth',out.getvalue())
            self.assertIn('password=test-secret',out.getvalue())

    def test_repository_helper_requires_exact_host_and_path(self):
        url = 'https://git.example.org/team/app.git'
        with patch.object(cred.Vault,'read',return_value=('demo','placeholder')) as read:
            for host,path in [('other.example.org','team/app.git'),('git.example.org','other/app.git'),
                              ('git.example.org','team/app.git')]:
                out = io.StringIO()
                cred.respond(url,'get',io.StringIO(f'protocol=https\nhost={host}\npath={path}\n\n'),out)
                self.assertEqual(bool(out.getvalue()),host=='git.example.org' and path=='team/app.git')
            read.assert_called_once()

    def test_manager_without_saved_token(self):
        url = 'https://bitbucket.org/team/repo.git'
        args = ['git','-c','credential.helper=','-c','credential.helper=wincred',
                '-c','credential.useHttpPath=true','-c','http.followRedirects=false','push','origin']
        with patch.object(cred,'vault') as vault, patch.object(cred,'windows_manager',return_value='manager-core'):
            vault.return_value.path.exists.return_value = False
            command = cred.git_command(args,url)
            self.assertEqual(command,args[:4]+['credential.helper=manager-core']+args[7:])
            self.assertEqual(cred.git_command(args,'https://example.org/team/repo'),args)
            vault.return_value.path.exists.return_value = True
            self.assertNotIn('credential.helper=manager-core',cred.git_command(args,url))

    def test_reset_other_helpers(self):
        with patch.object(Path,'exists',return_value=True):
            args = cred.git_command([*git_ops.GIT,'clone',URL],URL)
            self.assertEqual(args[2],'credential.helper=')
            self.assertIn('git_credentials.py',args[4])
            self.assertNotIn('credential.helper='+git_ops.HELPER,args)
            self.assertNotIn('test-secret',str(args))

    def test_ssh_offer(self):
        for cls in PROVIDERS:
            url = cls().url('team/repo')
            with redirect_stdout(io.StringIO()) as out:
                access.explain('Failed to connect',url)
            self.assertIn('git@'+cls.site+':team/repo.git',out.getvalue())

    def test_origin_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = str(Path(tmp).resolve())
            subprocess.run(['git','init','-q',folder],check=True)
            subprocess.run(['git','-C',folder,'remote','add','origin',URL],check=True)
            ui = Mock(data={'repos':[[URL,folder]]})
            ui.remember.side_effect = ui.data.__setitem__
            ui.ask.return_value = 'APPLY'
            with patch.object(access,'probe',side_effect=[False,True]), patch.object(git_ops.run_history,'record'):
                access.switch(ui,URL,folder)
                self.assertEqual(git_ops.origin(folder),URL)
                ui.ask.assert_not_called()
                access.switch(ui,URL,folder)
                self.assertEqual(git_ops.origin(folder),access.ssh_url(URL))
                self.assertEqual(ui.data['repos'],[[access.ssh_url(URL),folder]])

    def test_no_overwrite_existing_key(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path,'home',return_value=Path(tmp)):
            path = Path(tmp)/'.ssh'/'id_ed25519_github'
            path.parent.mkdir()
            path.write_text('placeholder')
            with patch.object(access,'page'), patch.object(subprocess,'run') as run:
                access.key_setup(Mock(),'github.com')
            run.assert_not_called()
