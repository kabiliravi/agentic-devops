# SPDX-License-Identifier: GPL-3.0-only
"""Offline reproduction of pull, approval and logging outcomes."""
from contextlib import redirect_stdout
from pathlib import Path
import io
import tempfile
import unittest
from unittest.mock import Mock, patch

import git_ops as git
import run_history as history

URL = 'https://github.com/example/demo.git'


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.ui = Mock(slug='git-operations',data={'repos':[[URL,str(self.root)]]})
        self.ui.remember.side_effect = self.ui.data.__setitem__
        self.ui.ask.return_value = 'APPLY'
        logs = patch.object(history.ui,'log_folder',return_value=self.root)
        logs.start()
        self.addCleanup(logs.stop)

    def test_commit_cancel_receipt_in_viewer(self):
        with self.assertRaises(git.Jump), history.operation(self.ui,'commit'):
            history.reason(self.ui,'review-cancelled')
            raise git.Jump('BACK')
        with patch.object(history.ui,'VT',False), redirect_stdout(io.StringIO()) as output:
            history.browse(self.ui,latest=True)
        self.assertIn('COMMIT | CANCELLED',output.getvalue())
        self.assertIn('Commit declined at final review',output.getvalue())
        self.assertNotIn(URL,output.getvalue())

    def test_blocked_and_review(self):
        self.ui.data['pending']=['push',URL,str(self.root)]
        with patch.object(git,'call') as call, self.assertRaises(ValueError):
            git.dispatch(self.ui,'U')
        call.assert_not_called()
        text = self.ui.last_git_log.read_text()
        self.assertTrue(text.startswith('PULL | BLOCKED\n'))
        self.assertIn('Pending operation: push',text)
        self.assertNotIn(URL,text)
        self.assertNotIn(str(self.root),text)
        self.ui.ask.return_value=''
        git.dispatch(self.ui,'Q')
        self.assertTrue(self.ui.data['pending'])
        self.ui.ask.return_value='REVIEWED'
        git.dispatch(self.ui,'Q')
        self.assertFalse(self.ui.data['pending'])

    def test_grouped_pull(self):
        def result(args,*a,**kw):
            return Mock(returncode=0,stdout='abc' if 'rev-parse' in args else '',stderr='')
        with patch.object(git,'origin',return_value=URL),patch.object(git,'call',side_effect=result), \
             patch.object(git,'read',side_effect=['main','','abc']):
            git.dispatch(self.ui,'U')
        self.assertEqual(len(list((self.root/'runs').glob('*.log'))),1)
        text = history.read_lines(self.ui.last_git_log)
        self.assertEqual(text[0],'PULL | SUCCESS')
        self.assertIn('Pull completed. HEAD was already up to date.',text)
        self.assertIn('2. pull | passed | exit 0',text)
        self.assertIn('3. status | passed | exit 0',text)
        self.assertEqual(history.history_label(self.ui.last_git_log,'old'),'PULL | SUCCESS')
        with patch.object(history.ui,'VT',False),redirect_stdout(io.StringIO()) as out:
            history.browse(self.ui,latest=True)
        self.assertIn('PULL | SUCCESS',out.getvalue())

    def test_failure_sanitized(self):
        failure=Mock(returncode=128,stderr='Failed to connect private-secret')
        with patch.object(git,'call',return_value=failure),self.assertRaises(git.Jump):
            git.execute(self.ui,'pull','Test',['git','pull'],self.root,URL,True)
        text=self.ui.last_git_log.read_text()
        self.assertIn('PULL | FAILED',text)
        self.assertIn('exit 128',text)
        self.assertNotIn('private-secret',text)

    def test_cancel(self):
        self.ui.ask.return_value=''
        with patch.object(git,'call') as call, self.assertRaises(git.Jump):
            git.execute(self.ui,'pull','Test',['git','pull'],self.root,URL,True)
        call.assert_not_called()
        self.assertEqual(self.ui.last_git_result,'PULL | CANCELLED')

    def test_legacy(self):
        with patch.object(history.ui,'read_log',return_value=[r'status\ncommand | passed\n']):
            self.assertEqual(history.read_lines(None)[:2],['status','command | passed'])
