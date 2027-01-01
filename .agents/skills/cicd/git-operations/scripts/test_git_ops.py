# SPDX-License-Identifier: GPL-3.0-only
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import git_ops as ops

URL = 'https://github.com/team/demo.git'


class Tests(unittest.TestCase):
    def setUp(self):
        self.ui = Mock(data={})
        self.ui.remember.side_effect = self.ui.data.__setitem__
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.receipts = patch.object(ops.run_history,'record')
        self.receipts.start()
        self.addCleanup(self.receipts.stop)

    def test_endpoints(self):
        for url in [URL,'git@github.com:team/demo.git','git://git.example/demo','ssh://git@example.org:2222/demo']:
            ops.endpoint(url)
        for url in ['https://a:token@host/repo','https://host/project?secret','-upload-pack',
                    'ssh://git:secret@host/repo','https://host/../repo','https://host/repo\n']:
            with self.assertRaises(ValueError):
                ops.remember(self.ui,url)
        self.assertFalse(self.ui.data)

    def test_history(self):
        for number in range(11):
            ops.remember(self.ui,URL+str(number))
        self.ui.data['history_initialized']=True
        self.ui.menu.return_value='H'
        with patch('repository_history.console.key',return_value='10'):
            ops.select(self.ui)
        self.assertEqual(self.ui.data['repos'][0],[URL+'1',''])
        self.assertEqual(len(self.ui.data['repos']),11)

    def test_cancel(self):
        self.ui.ask.return_value=''
        with patch.object(ops,'call') as invoke, self.assertRaises(ops.Jump):
            ops.execute(self.ui,'push','review',['git','push'],None,URL,True)
        invoke.assert_not_called()

    def test_auth(self):
        for action in ('push','pull','clone'):
            self.ui.ask.side_effect=['APPLY','SETUP']
            denied=Mock(returncode=1,stderr='Authentication failed')
            with patch.object(ops,'call',return_value=denied) as invoke, patch('provider_access.menu') as menu, self.assertRaises(ops.Jump):
                ops.execute(self.ui,action,'review',['git',action],None,URL,True)
            invoke.assert_called_once()
            menu.assert_called_once_with(self.ui,'GitHub',URL)

    def test_network_failure_is_not_auth(self):
        self.ui.ask.return_value='APPLY'
        with patch.object(ops,'call',return_value=Mock(returncode=1,stderr='Failed to connect')), self.assertRaises(ops.Jump):
            ops.execute(self.ui,'push','review',['git','push'],None,URL,True)
        self.assertTrue(self.ui.data['pending'])
        self.ui.ask.assert_called_once()

    def test_actions(self):
        self.ui.menu.side_effect=['D','1']
        self.ui.ask.return_value='main'
        with patch.object(ops,'execute',return_value=json.dumps([{'name':'CI','id':123}])) as run:
            ops.github(self.ui,'git@github.com:team/demo.git')
        self.assertEqual(run.call_args.args[3],['gh','workflow','run','123','--ref','main','--repo','github.com/team/demo'])
        self.assertTrue(run.call_args.args[-1])

    def test_git_lifecycle(self):
        remote=self.root/'remote.git'
        checkout=self.root/'checkout'
        def git(*args):
            subprocess.run(['git',*args],capture_output=True,check=True)
        git('init','--bare','-b','main',remote)
        ops.remember(self.ui,URL)
        self.ui.ask.side_effect=[str(checkout),'APPLY','note.txt','APPLY','APPLY','APPLY','APPLY']
        self.ui.edit.return_value='docs: add note'
        # Substitute a disposable local bare repository only for network calls.
        real=ops.call
        def local(args,path=None):
            if 'clone' in args or 'push' in args or 'pull' in args or 'ls-remote' in args:
                args=[str(remote) if x in (URL,'origin') else x for x in args]
                return subprocess.run(args,cwd=path,text=True,capture_output=True,timeout=15)
            return real(args,path)
        with patch.object(ops,'call',side_effect=local):
            with patch.object(ops,'origin',return_value=URL):
                ops.dispatch(self.ui,'C')
            git('-C',checkout,'remote','set-url','origin',URL)
            git('-C',checkout,'config','user.name','Test')
            git('-C',checkout,'config','user.email','test@example.org')
            (checkout/'note.txt').write_text('example\n')
            ops.dispatch(self.ui,'D')
            ops.dispatch(self.ui,'M')
            ops.dispatch(self.ui,'P')
            ops.dispatch(self.ui,'U')
            self.assertEqual(ops.read(['git','rev-parse','HEAD'],remote),
                             ops.read(['git','rev-parse','HEAD'],checkout))

    def test_decline_storage(self):
        self.ui.ask.return_value = ''
        with patch.object(ops, 'call') as invoke:
            ops.login(self.ui, URL)
        invoke.assert_not_called()
        self.assertEqual(self.ui.data, {})

    def test_key_is_never_saved_in_preferences(self):
        key = self.root/'fixture'
        key.touch()
        self.ui.ask.side_effect = ['ADD', str(key), '']
        with patch.object(subprocess, 'run', return_value=Mock(returncode=0)) as run:
            ops.login(self.ui, 'git@github.com:owner/project.git')
        self.assertEqual(run.call_args.args[0][:2],['ssh-add','-t'])
        self.assertGreater(int(run.call_args.args[0][2]),27*86400)
        self.assertEqual(self.ui.data, {})

    def test_changed_origin_stops_before_push(self):
        ops.remember(self.ui, URL, self.root)
        with patch.object(ops, 'origin', side_effect=[URL, URL+'2']), self.assertRaises(ValueError):
            ops.dispatch(self.ui, 'P')
        self.ui.ask.assert_not_called()

    def test_no_plain_git_push(self):
        ops.remember(self.ui, 'git://example.org/demo', self.root)
        with self.assertRaises(ValueError):
            ops.dispatch(self.ui, 'P')
