# SPDX-License-Identifier: GPL-3.0-only
"""Git write checks in temporary directories. Never contact a real provider."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import git_check
import git_ops as git
import run_history as history


class WriteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root/'checkout'
        self.url = 'https://github.com/example/test.git'
        self.ui = Mock(slug='git-operations',data={'repos':[[self.url,str(self.repo)]]})
        self.ui.log = self.root/'session.log'
        self.ui.remember.side_effect = self.ui.data.__setitem__
        self.root.chmod(0o700)
        mock = patch.object(history.ui,'log_folder',return_value=self.root)
        mock.start()
        self.addCleanup(mock.stop)
        subprocess.run(['git','init','-q',str(self.repo)],check=True)
        subprocess.run(['git','-C',str(self.repo),'remote','add','origin',self.url],check=True)

    def test_picker_and_absolute_path(self):
        name = self.repo/'note one.txt'
        name.write_text('test')
        self.ui.ask.side_effect = ['', 'APPLY', '"'+str(name)+'"', 'APPLY']
        self.ui.menu.return_value = '1'
        git.dispatch(self.ui,'D')
        self.assertIn('note one.txt',git.read(['git','diff','--cached','--name-only'],self.repo))
        name.write_text('update')
        git.dispatch(self.ui,'D')
        self.assertFalse(git.read(['git','diff','--name-only'],self.repo))
        self.assertIn('Step stage exit 0',self.ui.log.read_text())

    def test_missing_path_never_sets_pending(self):
        self.ui.ask.return_value='sensitive-filename'
        with self.assertRaises(git.Jump):
            git.dispatch(self.ui,'D')
        self.assertFalse(self.ui.data.get('pending'))
        for log in (self.ui.log,self.ui.last_git_log):
            text=log.read_text()
            self.assertIn('could not match the path',text)
            self.assertNotIn('sensitive-filename',text)
            self.assertIn('exit 128',text)

    def test_failed_add_reconciles_only_unchanged_index(self):
        self.ui.ask.return_value='APPLY'
        for after in ('original','changed',None):
            self.ui.data.pop('pending',None)
            with patch.object(git,'index_state',side_effect=['original',after]), \
                 patch.object(git,'call',return_value=Mock(returncode=128,stderr='index.lock')), \
                 self.assertRaises(git.Jump):
                git.execute(self.ui,'stage','Stage',['git','add','--','file'],self.repo,self.url,True)
            self.assertEqual(bool(self.ui.data['pending']),after!='original')
            self.assertIn('index lock',self.ui.last_git_log.read_text())

    def test_existing_lock_preserved(self):
        (self.repo/'a').write_text('changed')
        lock=self.repo/'.git'/'index.lock'
        lock.write_text('owned by another process')
        self.ui.ask.side_effect=['a','APPLY']
        with self.assertRaises(git.Jump):
            git.dispatch(self.ui,'D')
        self.assertEqual(lock.read_text(),'owned by another process')
        self.assertIn('index lock',self.ui.log.read_text())

    def test_real_local_push(self):
        self.assertTrue(git_check.verify(self.repo))
        self.assertEqual(git.read(['git','status','--porcelain'],self.repo),'')

    def test_network_denied_before_test_branch(self):
        with patch('builtins.input',return_value='PUBLISH'), \
                patch.object(git_check.git_credentials,'git_command',side_effect=lambda args,url:args), \
                patch.object(git,'origin',return_value=self.url), \
                patch.object(git,'call',return_value=Mock(returncode=128,stderr='Failed to connect')) as call, \
                self.assertRaisesRegex(ValueError,'clone'):
            git_check.verify(self.repo,True)
        call.assert_called_once()
