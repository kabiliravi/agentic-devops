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


class InitialFetch(unittest.TestCase):
    def test_early_checkout_routes_to_job_not_script(self):
        import build_monitor as monitor
        c=Mock()
        c.request.return_value=(200,{},b"""Checking out git https://bitbucket.org/team/project.git into /job@script to read qa.Jenkinsfile
using credential ci-reader
 > git fetch --tags -- https://bitbucket.org/team/project.git +refs/heads/*
fatal: Authentication failed for 'https://bitbucket.org/team/project.git/'
Finished: FAILURE""")
        with (patch("sys.stdin.isatty",return_value=True),patch("sys.stdout.isatty",return_value=True),
              patch("terminal.ask",return_value="G"),patch("menus.menu",return_value="C"),
              patch.object(check,"inspect",return_value=check.Report()) as inspect,
              patch("job_admin.administration") as admin,patch("build_monitor.logbook.capture")):
            monitor.capture(c,"job/demo/",17,"FAILURE")
            inspect.assert_called_once_with(c,"job/demo/",build=None)
            admin.assert_called_once()
            self.assertEqual(admin.call_args.args[2:],("C","job/demo/"))

    def test_initial_auth(self):
        report=check.Report()
        check.console(report,"""Checking out git https://bitbucket.org/team/project.git into /job@script to read qa.Jenkinsfile
using credential ci-reader
 > git fetch --tags -- https://bitbucket.org/team/project.git +refs/heads/*
fatal: Authentication failed for 'https://bitbucket.org/team/project.git/'
Finished: FAILURE""")
        self.assertTrue(report.checkout.initial_fetch)
        self.assertEqual(report.checkout.selected_id,"ci-reader")
        self.assertFalse(report.checkout.missing)
        self.assertEqual(report.checkout.repo,"https://bitbucket.org/team/project")
        menu=Mock(return_value="0")
        with patch.object(check,"inspect",return_value=report),patch.object(check,"inventory") as inventory:
            check.review(Mock(),"job/demo/",menu,standalone=True)
            inventory.assert_not_called()
            self.assertIn("ci-reader",menu.call_args.args[0])

    def test_later_failure(self):
        evidence=fix.Evidence()
        evidence.read("Checking out git repo into path to read Jenkinsfile"+chr(10)+"[Pipeline] Start of Pipeline"+chr(10)+LOG)
        self.assertFalse(evidence.initial_fetch)

    def test_git_read(self):
        import credential_repair as repair
        with patch("http.client.HTTPSConnection") as client:
            response=client.return_value.getresponse.return_value
            response.status=200
            response.getheader.side_effect=lambda name,default: "application/x-git-upload-pack-advertisement" if name=="Content-Type" else default
            response.read.side_effect=io.BytesIO(b"001e# service=git-upload-pack\n00000031"+b"a"*40+b" HEAD").read
            repair.bitbucket_read("https://bitbucket.org/team/project","user","fixture")
            client.assert_called_once_with("bitbucket.org",timeout=15)
            response.status=302
            with self.assertRaises(repair.Problem):
                repair.bitbucket_read("https://bitbucket.org/team/project","user","fixture")
            with self.assertRaises(repair.Problem):
                repair.bitbucket_read("https://bitbucket.org.bad.example/team/project","user","fixture")
            self.assertEqual(client.call_count,2)

    def test_packet_formats(self):
        import credential_repair as repair
        def packet(data):
            return ("%04x"%(len(data)+4)).encode()+data
        ref=packet(b"b"*40+b" refs/heads/master\x00multi_ack\n")
        for ending in (b"",b"\n",b"\r\n"):
            marker=packet(b"# service=git-upload-pack"+ending)
            self.assertIn("references",repair.verify_advertisement(io.BytesIO(marker+b"0000"+ref)))
        v2=packet(b"version 2\n")+packet(b"ls-refs=unborn\n")
        self.assertIn("v2",repair.verify_advertisement(io.BytesIO(v2)))
        for data in (b"",b"001e# service=git-upload-pack",b"FFFF",b"<html>",packet(b"ERR private-text")):
            with self.assertRaises(repair.Problem) as failure:
                repair.verify_advertisement(io.BytesIO(data))
            self.assertNotIn("private-text",str(failure.exception))


class WorkspaceUpdate(unittest.TestCase):
    def setUp(self):
        import credential_repair
        self.repair=credential_repair
        self.c=Mock(auth=True)
        self.c.parts.scheme="https"
        self.old=b"<flow-definition><definition><scm><userRemoteConfigs><hudson.plugins.git.UserRemoteConfig><url>https://bitbucket.org/kabisystems/demo.git</url><credentialsId>reader</credentialsId></hudson.plugins.git.UserRemoteConfig></userRemoteConfigs><branches>master</branches></scm><scriptPath>demo.Jenkinsfile</scriptPath></definition></flow-definition>"
        self.new=self.old.replace(b"kabisystems",b"systeminventors")
        self.ask=self.enterContext(patch.object(self.repair,"ask",side_effect=["","UPDATE demo"]))

    def change(self,*values):
        self.c.request.side_effect=[(200,{},raw) for raw in values]
        return self.repair.change_workspace(self.c,"job/demo/","reader","https://bitbucket.org/kabisystems/demo")

    def test_saved(self):
        self.assertEqual(self.change(self.old,self.old,b"",self.new),"https://bitbucket.org/systeminventors/demo")
        self.assertEqual(self.c.request.call_args_list[2].kwargs["body"],self.new)
        self.assertTrue(all(call.args==("job/demo/config.xml",) for call in self.c.request.call_args_list))

    def test_cancel(self):
        self.ask.side_effect=["",""]
        self.change(self.old)
        self.c.request.assert_called_once()

    def test_drift(self):
        with self.assertRaises(self.repair.Problem):
            self.change(self.old,self.new)
        self.assertEqual(self.c.request.call_count,2)

    def test_remote_http_uses_approved_api_session(self):
        self.c.parts.scheme="http"
        self.c.parts.hostname="ci.example"
        self.c.http_opt_in=True
        with patch("repair_tunnel.open_tunnel") as tunnel:
            self.change(self.old,self.old,b"",self.new)
            tunnel.assert_not_called()
        self.assertEqual(self.c.request.call_count,4)

    def test_http_without_approval(self):
        self.c.parts.scheme="http"
        self.c.http_opt_in=False
        with self.assertRaises(self.repair.Problem):
            self.change(self.old)
        self.c.request.assert_not_called()

    def test_stale_readback(self):
        with self.assertRaises(self.repair.Problem):
            self.change(self.old,self.old,b"",self.old)

    def test_wrong_id_or_redacted(self):
        for value in [b"other",b"********"]:
            with self.assertRaises(self.repair.Problem):
                self.change(self.old.replace(b"reader",value))
        self.ask.assert_not_called()
