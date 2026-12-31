# SPDX-License-Identifier: GPL-3.0-only
import io
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import forge_providers as providers
import git_ops as ops
import repo_browser as browser

URL = 'https://github.com/team/project.git'


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.ui = Mock(data={})
        self.ui.remember.side_effect = self.ui.data.__setitem__
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.repo = self.root / 'project'
        self.git('init','-b','main',str(self.repo))
        receipts = patch.object(ops.run_history,'record')
        receipts.start()
        self.addCleanup(receipts.stop)

    def git(self,*args):
        return subprocess.run(['git',*args],cwd=self.root,text=True,capture_output=True,check=True).stdout

    def test_existing_and_second_remote(self):
        self.ui.ask.side_effect = [str(self.root),'APPLY','APPLY']
        browser.checkout(self.ui,URL)
        browser.add_remote(self.ui,self.repo,'upstream','git@github.com:source/project.git')
        self.assertEqual(self.git('-C',str(self.repo),'remote').splitlines(),['origin','upstream'])
        self.assertEqual(ops.origin(self.repo),URL)
        with self.assertRaises(ValueError):
            browser.add_remote(self.ui,self.repo,'origin',URL)
        self.assertEqual(self.ui.data['repos'],[[URL,str(self.repo)]])

    def test_no_reclone_or_overwrite(self):
        self.git('-C',str(self.repo),'remote','add','origin',URL)
        self.ui.ask.return_value = str(self.root)
        with patch.object(ops,'clone') as clone:
            browser.checkout(self.ui,'git@github.com:team/project.git')
            with self.assertRaises(ValueError):
                browser.checkout(self.ui,'https://gitlab.com/team/project.git')
            clone.assert_not_called()
        self.assertEqual(ops.origin(self.repo), URL)

    def test_new_checkout(self):
        self.ui.ask.return_value = str(self.root)
        with patch.object(ops,'clone') as clone:
            browser.checkout(self.ui,'https://gitlab.com/team/new.git')
            clone.assert_called_once_with(self.ui,'https://gitlab.com/team/new.git',self.root/'new')

    def test_git_snapshot(self):
        sub = self.repo/'dir'
        sub.mkdir()
        file = sub/'file.txt'
        file.write_bytes(b'text\n')
        self.git('-C',str(self.repo),'add','dir')
        self.git('-C',str(self.repo),'-c','user.name=Test','-c','user.email=test@example.org','commit','-m','test')
        file.write_bytes(b'local edit')
        self.ui.ask.side_effect = ['HEAD','FETCH']
        self.ui.menu.side_effect = ['1','1','B','B']
        original = ops.call

        def fixture(args,*a,**kw):
            if 'fetch' in args:
                args = [str(self.repo) if part == URL else part for part in args]
                return subprocess.run(args,cwd=a[0],capture_output=True,text=True)
            return original(args,*a,**kw)

        with patch.object(ops,'call',side_effect=fixture), patch.object(browser,'text_view') as viewer:
            browser.snapshot(self.ui,URL)
            viewer.assert_called_once()
            self.assertEqual(viewer.call_args.args[1],b'text\n')
        self.assertEqual(file.read_bytes(),b'local edit')

    def test_safe_text(self):
        for data in (b'one\x00two',b'\xff',b'a'*(providers.LIMIT+1)):
            with self.assertRaises(ValueError):
                browser.text_view('example',data)
        with patch.object(browser.console,'VT',False), redirect_stdout(io.StringIO()) as out:
            browser.text_view('example',b'\x1b[2Jhello')
        self.assertNotIn('\x1b',out.getvalue())
        self.assertIn('hello',out.getvalue())


class ProviderTests(unittest.TestCase):
    def test_workspace_url(self):
        self.assertEqual(providers.workspace_name(providers.GitLab(),'https://gitlab.com/team/sub'),'team/sub')
        with self.assertRaises(ValueError):
            providers.workspace_name(providers.GitHub(),'https://github.com.example/team')

    def test_github_tree(self):
        client = providers.GitHub()
        client.get = Mock(return_value=({'tree':[
            dict(mode='100644',type='blob',path='a',sha='123'),
            dict(mode='120000',type='blob',path='link',sha='456')]},None))
        self.assertEqual(client.tree('team/repo','main','',1),([('a',False,'123')],False))

    def test_gitlab_subgroup(self):
        client = providers.GitLab()
        client.listing = Mock(return_value=([dict(mode='040000',type='tree',name='a',path='a')],True))
        self.assertEqual(client.tree('group/team/repo','HEAD','',1),([('a',True,'a')],True))
        self.assertIn('group%2Fteam%2Frepo',client.listing.call_args.args[0])

    def test_bitbucket_paths(self):
        client = providers.Bitbucket()
        client.listing = Mock(return_value=([dict(type='commit_file',path='a b/c')],False))
        self.assertEqual(client.tree('owner/repo','main','a b',1),([('c',False,'a b/c')],False))
        self.assertIn('a%20b/',client.listing.call_args.args[0])

    def test_provider_errors_do_not_follow_redirect(self):
        client = providers.GitHub()
        with patch.object(providers.http.client,'HTTPSConnection') as connection:
            connection.return_value.getresponse.return_value.status = 302
            with self.assertRaises(ValueError):
                client.get('/user')
            connection.assert_called_once_with('api.github.com',timeout=25)
