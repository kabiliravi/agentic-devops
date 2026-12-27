# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch, Mock

import checkout_review as fix
import requirements_check as check

LOG = """[Pipeline] { (Declarative: Checkout SCM)
using credential working-key
 > git config remote.origin.url https://bitbucket.org/team/project.git # timeout=10
 > git fetch --tags --force --progress -- https://bitbucket.org/team/project.git +refs/heads/*
 > git checkout -f 4d46366a5e70fad2969f35e3b681dd65b5b82725 # timeout=10
[Pipeline] // stage
Error: No such object: example/image:tag
Status: Downloaded newer image for example/image:tag
[Pipeline] withDockerContainer
$ docker run -e ******** example/image:tag cat
$ docker top abc -eo pid,comm
[Pipeline] { (Prepare)
[Pipeline] git
Warning: CredentialId "old_key" could not be found.
Warning: JENKINS-30600: special launcher ...
 > git config remote.origin.url https://hidden@bitbucket.org/team/project.git # timeout=10
 > git fetch --tags --force --progress -- https://hidden@bitbucket.org/team/project.git +refs/heads/*
ERROR: Error fetching remote repo 'origin'
fatal: Authentication failed for 'https://bitbucket.org/team/project.git/'
[Pipeline] // stage
[Pipeline] { (Unit Tests)
Stage "Unit Tests" skipped due to earlier failure(s)
Finished: FAILURE"""
SOURCE = """stage('Prepare') {
    git branch: 'master',
        credentialsId: 'old_key', url: 'https://hidden@bitbucket.org/team/project.git'
}
"""


class Checkout(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve()/'qa-api.Jenkinsfile'
        self.path.write_bytes(b'\xef\xbb\xbf' + SOURCE.replace('\n','\r\n').encode())
        self.copy = self.path.with_name(self.path.name+'.review')
        self.output = io.StringIO()
        ctx = redirect_stdout(self.output)
        ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)

    def plan(self, log=LOG):
        r = check.Report()
        check.console(r, log)
        check.local_scan(r, self.path.name, self.path.parent)
        return fix.preview(r)

    def test_correlation_and_draft(self):
        before = self.path.read_bytes()
        plan = self.plan()
        self.assertIsNotNone(plan)
        for word in ('Prepare', 'Docker reached', 'JENKINS-30600', 'old_key', 'working-key', 'line 3'):
            self.assertIn(word, self.output.getvalue())
        self.assertNotIn('hidden', self.output.getvalue())
        with patch('checkout_review.ask', return_value='DRAFT'):
            fix.draft(plan)
            fix.draft(plan)
        self.assertIn('No overwrite', self.output.getvalue())
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.copy.read_bytes(), before.replace(b'old_key',b'working-key').replace(b'hidden@',b''))

    def test_different_repo_ambiguous_and_missing(self):
        for log in [LOG.replace('team/project','team/other',2), LOG.replace('working-key','old_key'),
                    LOG.replace('using credential working-key',''), LOG + '\n' + LOG,
                    LOG.replace('FAILURE','SUCCESS'), LOG.split("Finished:")[0], LOG.replace('old_key','different')]:
            self.assertIsNone(self.plan(log))
        self.assertFalse(self.copy.exists())

    def test_no_blind_edits(self):
        for source in (SOURCE*2, '/*\n'+SOURCE+'*/', "sh '''\n"+SOURCE+"'''",
                       SOURCE.replace("Prepare", "Different stage"), SOURCE.replace("'old_key'",'env.KEY'), SOURCE.replace('team/project','team/other')):
            self.path.write_text(source)
            self.assertIsNone(self.plan())

    def test_local_apply(self):
        before = self.path.read_bytes()
        with patch("checkout_review.ask", return_value="APPLY"), patch("tempfile.tempdir", str(self.path.parent)):
            fix.draft(self.plan())
        backup = next(self.path.parent.glob("jenkins-source-backup-*"))/self.path.name
        self.assertEqual(backup.read_bytes(), before)
        self.assertEqual(self.path.read_bytes(), before.replace(b"old_key", b"working-key").replace(b"hidden@", b""))
        self.assertIn("Local fix verified", self.output.getvalue())

    def test_cancel_and_stale(self):
        plan = self.plan()
        with patch('checkout_review.ask', return_value=''):
            fix.draft(plan)
        self.assertFalse(self.copy.exists())
        self.path.write_text("changed")
        with patch("checkout_review.ask", return_value="APPLY"):
            fix.draft(plan)
        self.assertEqual(self.path.read_text(), "changed")
        with patch('checkout_review.ask', return_value='DRAFT'):
            fix.draft(plan)
        self.assertFalse(self.copy.exists())

    def test_parenthesized_and_reversed(self):
        self.path.write_text("git(url: 'https://bitbucket.org/team/project', credentialsId: 'old_key')")
        self.assertIsNotNone(self.plan())

    def test_connected_review(self):
        client = Mock()
        client.read.return_value = dict(number=42, building=False, result='FAILURE')
        client.request.side_effect = [(200,{},b'<flow-definition/>'), (200,{},LOG.encode())] * 2
        menu = Mock(side_effect=['A','0'])
        with patch.object(check, 'inventory', return_value=(set(),set(),{})), patch(
                'checkout_review.ask', return_value='DRAFT'):
            check.review(client, 'job/demo/', menu, standalone=True, local=(self.path.name, self.path.parent))
        self.assertTrue(self.copy.is_file())
        self.assertIn('A', menu.call_args.args[1])
        self.assertNotIn('D', menu.call_args.args[1])

    def test_workspace(self):
        client = Mock()
        client.read.return_value = dict(number=42, building=False, result='FAILURE')
        client.request.side_effect = [(200,{},b'<flow-definition><definition><scriptPath>qa-api.Jenkinsfile</scriptPath></definition></flow-definition>'),
                                      (200,{},SOURCE.encode()), (200,{},LOG.encode())]
        r = check.inspect(client, 'job/demo/', local='workspace')
        self.assertIsNone(fix.preview(r))
        self.assertIn('Proposed change', self.output.getvalue())
        self.assertFalse(self.copy.exists())

    def test_offline(self):
        log = self.path.with_name('console.txt')
        log.write_text(LOG)
        with patch('requirements_check.ask', side_effect=[str(log), str(self.path)]), patch(
                'checkout_review.ask', return_value='DRAFT'):
            check.offline()
        self.assertTrue(self.copy.exists())
