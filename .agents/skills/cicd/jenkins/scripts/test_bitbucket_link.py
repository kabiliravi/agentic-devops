# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import os
from contextlib import redirect_stdout
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

import bitbucket_link as bridge
import jenkins_host as host
import git_access
import scm
import workflow  # Initialize terminal settings before mocking stdout.
from controller import Controller, Problem


class Link(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,SKILL_NO_VAULT="1"))
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.api = bridge.provider()
        self.ui = Mock(data={})
        self.c = Controller("http://jenkins.example")
        self.public = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI" + "A"*43 + " jenkins-creds"

    def test_dns_retry_before_admin(self):
        with patch("sys.stdin.isatty",return_value=True), patch.object(self.out,"isatty",return_value=True), patch(
                "shutil.which", return_value="ssh"), patch("subprocess.run", return_value=Mock(returncode=255)) as run, patch(
                "socket.getaddrinfo", side_effect=bridge.socket.gaierror):
            self.ui.ask.side_effect = ["vm", "22", "192.0.2.1", "!"]
            bridge.setup(self.c,self.api,self.ui)
        self.assertEqual(run.call_count, 2)
        self.assertIn("192.0.2.1", run.call_args.args[0])
        self.ui.remember.assert_not_called()

    def test_config_preserves_defaults_and_other_keys(self):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.input", return_value="CONFIG"):
            home = Path(tmp)
            folder = home/".ssh"
            folder.mkdir()
            (folder/"id_ed25519").write_text("fixture")
            host.shell_identity(home, "first")
            host.shell_identity(home, "second")
            self.assertEqual((folder/"id_ed25519").read_text(), "fixture")
            rule = (folder/"config").read_text()
            self.assertIn("bitbucket-first/id_ed25519", rule)
            self.assertIn("bitbucket.org,ssh.bitbucket.org user git", rule)
            self.assertIn("IdentitiesOnly yes", rule)

    def test_verify_uses_specific_key(self):
        self.ui.ask.return_value = "V"
        with patch("subprocess.run", return_value=Mock(returncode=0)) as run:
            bridge.verify_repo(self.ui, "vm", "22", "operator", "vm", "team/demo", "first", "ssh.bitbucket.org")
        cmd = run.call_args.args[0][-1]
        for term in ("sudo -H -u jenkins", "bitbucket-first/id_ed25519", "IdentitiesOnly=yes",
                     "StrictHostKeyChecking=yes", "ls-remote git@ssh.bitbucket.org:team/demo.git"):
            self.assertIn(term, cmd)

    def test_automatic_registration_requires_read_check(self):
        with patch("sys.stdin.isatty", return_value=True), patch.object(self.out, "isatty", return_value=True), patch(
                "shutil.which", return_value="ssh"), patch.object(bridge, "select_login", return_value=("vm", "jenkins")), patch.object(
                bridge, "receive", return_value=self.public), patch.object(self.api, "login"), patch.object(
                self.api, "publish", return_value=True) as publish, patch.object(bridge, "verify_repo") as verify:
            for error, read in ((None, False), (self.api.UploadRejected("400"), True), (None, True)):
                self.ui.ask.side_effect = ["vm", "22", "8080", "A"]
                publish.side_effect = error
                verify.return_value = read
                result = bridge.setup(self.c, self.api, self.ui, "team/demo", "", "jenkins-creds")
                self.assertEqual(bool(result), read and not error)
            self.assertEqual(verify.call_count, 3)

    def test_direct(self):
        self.ui.ask.return_value = "vm"
        with patch.object(bridge,"identify",return_value="vm") as check:
            self.assertEqual(bridge.select_login(self.ui,"example","22"), ("vm","jenkins"))
            check.assert_called_once_with("example","22","jenkins")

    def test_blank_then_correct_hostname_without_reset(self):
        self.ui.ask.side_effect = ["", "wrong", "debian-vm01"]
        with patch.object(bridge, "identify", return_value="debian-vm01") as check, patch("subprocess.run") as run:
            self.assertEqual(bridge.select_login(self.ui, "example", "22"), ("debian-vm01", "jenkins"))
            check.assert_called_once()
            run.assert_not_called()
        self.assertIn("No password reset", self.out.getvalue())
        self.assertIn("Hostname required", self.out.getvalue())
        self.assertIn("Hostname mismatch", self.out.getvalue())

    def test_fallback_without_reset(self):
        self.ui.ask.side_effect = ["operator","vm",""]
        with patch.object(bridge,"identify",side_effect=["","vm"]), patch("subprocess.run") as execute:
            self.assertEqual(bridge.select_login(self.ui,"example","22"), ("vm","operator"))
            execute.assert_not_called()

    def test_reset_then_verify(self):
        self.ui.ask.side_effect = ["operator","vm","E"]
        with patch.object(bridge,"identify",side_effect=["","vm","vm"]) as check, patch(
                "subprocess.run",return_value=Mock(returncode=0)) as execute:
            self.assertEqual(bridge.select_login(self.ui,"example","22"), ("vm","jenkins"))
            self.assertIn("sudo passwd jenkins",execute.call_args.args[0][-1])
            check.assert_called_with("example","22","jenkins")

    def test_mismatch(self):
        self.ui.ask.side_effect = ["operator","other","!"]
        with patch.object(bridge,"identify",side_effect=["","vm"]), patch("subprocess.run") as execute:
            self.assertIsNone(bridge.select_login(self.ui,"example","22"))
            execute.assert_not_called()

    def test_ssh_arguments(self):
        for value in ("-proxy", "host;ls", "bad@host"):
            with self.assertRaises(Problem):
                bridge.connection(value,"22","jenkins")
        self.assertIn("StrictHostKeyChecking=yes",bridge.connection("vm","22","jenkins"))
        args = shlex.split(bridge.remote_command(["team/repo","jenkins-creds","/",8080,"vm",""], True))
        self.assertEqual(args[:5], ["sudo","-H","-u","jenkins","--"])
        self.assertNotIn("private-fixture", str(args))

    def test_publish(self):
        self.ui.ask.side_effect = ["vm","22","team/demo","jenkins-creds","8080","A","ADD team/demo",""]
        cloud = Mock(repo="team/demo")
        cloud.keys.side_effect = [[],[dict(label="jenkins-creds",key=self.public)]]
        with patch("sys.stdin.isatty",return_value=True), patch.object(self.out,"isatty",return_value=True), patch(
                "shutil.which", return_value="ssh"), patch.object(bridge,"select_login",return_value=("vm","operator")), patch.object(
                bridge,"receive",return_value=self.public), patch.object(self.api,"login",return_value=cloud):
            self.assertIsNone(bridge.setup(self.c,self.api,self.ui,folder=""))
            self.assertIn("access remains unverified", self.out.getvalue())
        self.assertEqual(cloud.request.call_args.args[1]["key"],self.public)

    def test_pipeline_label_used_without_prompt(self):
        self.ui.ask.side_effect = ["vm", "22", "8080", "", ""]
        with patch("sys.stdin.isatty", return_value=True), patch.object(self.out, "isatty", return_value=True), patch(
                "shutil.which", return_value="ssh"), patch.object(bridge, "select_login", return_value=("vm", "operator")), patch.object(
                bridge, "receive", return_value=self.public), patch.object(bridge, "remote_command", return_value="cmd") as remote:
            bridge.setup(self.c, self.api, self.ui, "ssh://git@bitbucket.org/team/demo.git", "job/team/", "bitbucket_nasim")
        args = remote.call_args.args[0]
        self.assertEqual(args[:2], ["team/demo", "bitbucket_nasim"])
        self.assertIn("/job/team/credentials/store/folder/", args[2])

    def test_remote_storage(self):
        user = Mock(pw_name="jenkins",pw_uid=1001,pw_dir="/var/lib/jenkins")
        mark = self.api.fingerprint(self.public)
        private = Mock()
        private.read_text.return_value = "private-fixture"
        with patch.dict("sys.modules", {"pwd":Mock(getpwuid=Mock(return_value=user))}), patch(
                "os.geteuid",create=True,return_value=1001), patch("os.umask"), patch(
                "socket.gethostname",return_value="vm"), patch.object(host,"verify_controller"), patch(
                "getpass.getpass",return_value="token-fixture"), patch("builtins.input",side_effect=[
                    "admin","GENERATE jenkins-creds",""]), patch.object(host,"pair",return_value=(private,self.public)), patch.object(
                host,"request",side_effect=[None,{},None,{"jenkins-creds":"Bitbucket deploy "+mark}]) as request:
            host.run("team/demo","jenkins-creds","/credentials/",8080,"vm","")
        self.assertIn("/whoAmI/", request.call_args_list[0].args[1])
        xml = ET.fromstring(request.call_args_list[2].args[-1])
        self.assertEqual(xml.findtext("privateKeySource/privateKey"),"private-fixture")
        self.assertEqual(xml.findtext("username"),"git")
        self.assertIn("BITBUCKET_PUBLIC " + self.public,self.out.getvalue())
        self.assertNotIn("private-fixture",self.out.getvalue())
        self.assertNotIn("token-fixture",self.out.getvalue())

    def test_stream(self):
        child = Mock(stdout=io.BytesIO(b"prompt\r\nBITBUCKET_PUBLIC "+self.public.encode()+b"\r\n"))
        child.wait.return_value = 0
        with patch("subprocess.Popen") as start:
            start.return_value.__enter__.return_value = child
            self.assertEqual(bridge.receive(["ssh"]),self.public)

    @unittest.skipUnless(os.name=="posix" and Path("/usr/bin/ssh-keygen").exists(),"Unix permissions")
    def test_pair_reuse(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        key, public = host.pair(root,"jenkins-creds","team/demo",os.getuid())
        self.assertEqual(key.stat().st_mode & 0o777,0o600)
        self.assertEqual(host.pair(root,"jenkins-creds","team/demo",os.getuid())[1],public)
        with self.assertRaises(host.Stop):
            host.pair(root,"jenkins-creds","team/other",os.getuid())

    def test_scm_handoff(self):
        with patch("builtins.input",side_effect=["",""]), patch.object(
                bridge,"link",return_value=("ssh://git@bitbucket.org/team/repo.git","jenkins-creds")):
            body = scm.scm_pipeline(self.c,"job/team/","https://bitbucket.org/team/repo.git",Mock(return_value="B"))
        self.assertEqual(ET.fromstring(body).findtext(".//credentialsId"),"jenkins-creds")
        self.assertEqual(ET.fromstring(body).findtext(".//url"),"ssh://git@bitbucket.org/team/repo.git")

    def test_git_menu(self):
        with patch.object(bridge, "link", return_value=True) as link:
            git_access.guide(Mock(return_value="B"), self.c)
            link.assert_called_once_with(self.c)
