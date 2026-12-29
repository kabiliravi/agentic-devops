# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

import scm
import workflow as w


class ScmTests(unittest.TestCase):
    def setUp(self):
        self.output = io.StringIO()
        self.enterContext(redirect_stdout(self.output))
        self.url = "https://bitbucket.org/example/demo/src/master/qa-example-api.Jenkinsfile"
        self.c = Mock(url="https://ci.example.org", auth=True, http_opt_in=False)
        self.c.health.return_value = {}

    def test_urls(self):
        for url, clone, branch, path in (
            (self.url, "https://bitbucket.org/example/demo.git", "master", "qa-example-api.Jenkinsfile"),
            ("https://github.com/team/app/blob/dev/ci/Jenkinsfile",
             "https://github.com/team/app.git", "dev", "ci/Jenkinsfile"),
            ("https://gitlab.example.org/team/sub/app/-/blob/release%2Fqa/ci/my%20file",
             "https://gitlab.example.org/team/sub/app.git", "release/qa", "ci/my file"),
            ("https://git.example.org:8443/app.git", "https://git.example.org:8443/app.git", "main", "Jenkinsfile")
        ):
            self.assertEqual(scm.parse_source(url), (clone, branch, path))

    def test_unsafe_urls(self):
        for value in ("http://example.org/repo", "https://user@example.org/repo",
                      "https://example.org/app?token=x", "https://github.com/o/r/blob/main/%2e%2e/f"):
            with self.assertRaises(w.Problem):
                scm.parse_source(value)

    def test_private_create(self):
        self.c.read.side_effect = [{"jobs": []}, {"credentials": []}, {"credentials": [{"id": "git-read"}]},
                                   {"name": "demo", "color": "disabled", "_class": "example.WorkflowJob"}]
        self.c.request.return_value = (200, {}, b"")
        answers = [self.url, "", "", "3", "git-read", "2", "STORE git-read", "CREATE team/demo"]
        with patch("builtins.input", side_effect=answers), patch("sys.stdin.isatty", return_value=True), \
                patch("getpass.getpass", return_value="fixture<&>"):
            w.change(self.c, "Create", "team/demo", "job/team/job/demo/")
        first, second = self.c.request.call_args_list
        self.assertEqual(first.args[0], "job/team/credentials/store/folder/domain/_/createCredentials")
        cred = ET.fromstring(first.kwargs["body"])
        self.assertEqual(cred.findtext("username"), "x-bitbucket-api-token-auth")
        self.assertEqual(cred.findtext("password"), "fixture<&>")
        self.assertEqual(second.args[0], "job/team/createItem")
        job = ET.fromstring(second.args[2])
        self.assertEqual(job.findtext("definition/scriptPath"), "qa-example-api.Jenkinsfile")
        self.assertEqual(job.findtext(".//credentialsId"), "git-read")
        self.assertEqual(job.findtext(".//hudson.plugins.git.BranchSpec/name"), "*/master")
        self.assertEqual(job.findtext("disabled"), "true")
        self.assertNotIn(b"fixture", second.args[2])
        self.assertNotIn("fixture", self.output.getvalue())

    def test_public_and_existing(self):
        for answers, expected in ((["dev", "ci/build", "1"], None), (["dev", "ci/build", "2", "git"], "git")):
            with patch("builtins.input", side_effect=answers):
                job = ET.fromstring(scm.scm_pipeline(self.c, "", self.url, w.menu))
            self.assertEqual(job.findtext(".//credentialsId"), expected)
            self.assertEqual(job.findtext("definition/scriptPath"), "ci/build")
            self.assertEqual(job.findtext(".//hudson.plugins.git.BranchSpec/name"), "*/dev")
        self.c.request.assert_not_called()

    def test_bitbucket_levels(self):
        from menus import letters
        contexts=set()
        for kind,shortcut,level in (("1","R","Repository"),("2","A","Account"),("3","P","Project"),("4","W","Workspace")):
            self.c.http_opt_in=True
            self.c.read.side_effect=[{"credentials":[]},{"credentials":[{"id":"bot"}]}]
            self.c.request.return_value=(200,{},b"")
            with patch("sys.stdin.isatty",return_value=True), patch("menus.menu",return_value=kind) as menu, patch("scm.input",return_value="STORE bot"), patch("skill_vault.Vault") as vault, patch("credential_repair.bitbucket_read") as verify:
                user="x-bitbucket-api-token-auth" if kind=="2" else "x-token-auth"
                vault.return_value.choose.return_value=(user,"fixture")
                scm.store_credential(self.c,"",self.url,"bot",check_read=True)
                self.assertEqual(letters(*menu.call_args.args)[kind],shortcut)
                verify.assert_called_once_with(self.url.removesuffix(".git"),user,"fixture")
                vault.return_value.verified.assert_called_once_with(user,"fixture")
                contexts.add(tuple(vault.call_args.args[1]))
                xml=ET.fromstring(self.c.request.call_args.kwargs["body"])
                self.assertEqual(xml.findtext("username"),user)
                self.assertIn(level,xml.findtext("description"))
                self.assertEqual(xml.findtext("id"),"bot")
        self.assertEqual(len(contexts),4)

    def test_repository_token(self):
        self.c.read.side_effect = [{"credentials": []}, {"credentials": [{"id": "git"}]}]
        self.c.request.return_value = (200, {}, b"")
        with patch("sys.stdin.isatty", return_value=True), patch("getpass.getpass", return_value="fixture"), \
                patch("builtins.input", side_effect=["1", "STORE git"]):
            scm.store_credential(self.c, "", self.url, "git")
        xml = ET.fromstring(self.c.request.call_args.kwargs["body"])
        self.assertEqual(xml.findtext("username"), "x-token-auth")
        self.assertEqual(xml.findtext("password"), "fixture")
        self.assertNotIn("fixture", self.output.getvalue())

    def test_duplicate_and_cancel(self):
        with patch("sys.stdin.isatty", return_value=True), patch("getpass.getpass") as prompt:
            for entries in ([{"id": "git"}], []):
                self.c.read.return_value = {"credentials": entries}
                with patch("builtins.input", side_effect=["1", ""]), self.assertRaises(w.Problem):
                    scm.store_credential(self.c, "", self.url, "git")
            prompt.assert_not_called()
        self.c.request.assert_not_called()

    def test_failed_credential_verification_blocks_job(self):
        self.c.read.side_effect = [{"jobs": []}, {"credentials": []}, {"credentials": []}]
        self.c.request.return_value = (200, {}, b"")
        with patch("builtins.input", side_effect=[self.url, "", "", "3", "git", "1", "STORE git"]), \
                patch("sys.stdin.isatty", return_value=True), patch("getpass.getpass", return_value="fixture"), \
                self.assertRaises(w.Problem):
            w.change(self.c, "Create", "demo", "job/demo/")
        self.c.request.assert_called_once()
        self.assertEqual(self.c.request.call_args.args[0], "credentials/store/system/domain/_/createCredentials")
