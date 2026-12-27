# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
from contextlib import redirect_stdout
import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree

import credential_repair as repair
import requirements_check as check
from test_checkout_review import LOG


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.c = Mock(auth=True, allows_token=True, http_opt_in=False, url="https://ci.example")
        self.c.read.return_value = {"credentials": []}
        self.r = check.Report()
        self.job = "job/team/job/api/"

    def test_https_log_only(self):
        check.console(self.r, LOG.replace("old_key", "bitbucket_nasim"))
        self.c.read.side_effect = [{"credentials": []}] * 3 + [{"credentials": [{"id": "bitbucket_nasim"}]}]
        self.c.request.return_value = (200, {}, b"")
        with patch("sys.stdin.isatty", return_value=True), patch("menus.menu", return_value="2"), patch(
                "scm.input", return_value="STORE bitbucket_nasim"), patch("scm.hidden", return_value="fixture-secret"), patch(
                "skill_vault.Vault") as vault:
            vault.return_value.choose.return_value = None
            repair.repair(self.c, self.job, self.r, Mock(return_value="H"))
        self.c.request.assert_called_once()
        call = self.c.request.call_args
        self.assertEqual(call.args[0], "job/team/credentials/store/folder/domain/_/createCredentials")
        root = ElementTree.fromstring(call.kwargs["body"])
        self.assertEqual(root.findtext("id"), "bitbucket_nasim")
        self.assertEqual(root.findtext("username"), "x-bitbucket-api-token-auth")
        self.assertNotIn("fixture-secret", self.output.getvalue())
        self.assertNotIn("hidden@", self.output.getvalue())

    def test_ssh_from_log(self):
        check.console(self.r, """[Pipeline] git
Warning: CredentialId "deployKey" could not be found.
 > git config remote.origin.url git@ssh.bitbucket.org:team/demo.git
 > git fetch git@ssh.bitbucket.org:team/demo.git
git@ssh.bitbucket.org: Permission denied (publickey).
Finished: FAILURE""")
        self.assertEqual(self.r.checkout.protocol, "SSH")
        self.c.read.side_effect = [{"credentials": []}] * 2 + [{"credentials": [{"id": "deployKey"}]}] * 2
        with patch("bitbucket_link.link") as link:
            repair.repair(self.c, self.job, self.r, Mock(return_value="B"))
            link.assert_called_once_with(self.c, "ssh://git@ssh.bitbucket.org/team/demo.git",
                                         "job/team/", credential_id="deployKey")

    def test_source_and_xml(self):
        check.config(self.r, b"""<flow-definition><hudson.plugins.git.UserRemoteConfig>
        <url>https://bitbucket.org/team/cicd.git</url><credentialsId>ci</credentialsId>
        </hudson.plugins.git.UserRemoteConfig></flow-definition>""")
        self.r.groovy.append(("local", """
        git credentialsId: 'repo', url: 'git@bitbucket.org:team/app.git'
        checkout([$class: 'GitSCM', userRemoteConfigs: [[url: 'https://git.example/team/docs.git', credentialsId: 'docs']]])
        // git credentialsId: 'ignored', url: 'https://git.example/team/test'
        git credentialsId: env.DYNAMIC, url: 'https://git.example/team/app'
        """, None))
        self.assertEqual(repair.references(self.r), {("ci","https://bitbucket.org/team/cicd"),
            ("repo","ssh://git@bitbucket.org/team/app"), ("docs","https://git.example/team/docs")})

    def test_duplicate_in_ancestor_or_conflict(self):
        self.r.remotes.add(("key", "https://bitbucket.org/team/demo"))
        menu = Mock()
        self.c.read.side_effect = [{"credentials": []}, {"credentials": [{"id":"key"}]}]
        repair.repair(self.c, self.job, self.r, menu)
        self.c.read.side_effect = None
        self.r.remotes.add(("key", "ssh://git@bitbucket.org/team/demo"))
        repair.repair(self.c, self.job, self.r, menu)
        menu.assert_not_called()
        self.c.request.assert_not_called()

    def test_job_review_offers_repair(self):
        check.console(self.r, LOG)
        menu = Mock(side_effect=["G", "0"])
        with patch.object(check, "inspect", return_value=self.r), patch.object(
                check, "inventory", return_value=(set(), set(), {})), patch.object(repair, "repair") as run:
            check.review(self.c, self.job, menu, standalone=True)
        self.assertIn("G", menu.call_args_list[0].args[1])
        run.assert_called_once_with(self.c, self.job, self.r, menu)

    def test_denied_or_cancelled(self):
        self.r.remotes.add(("key", "https://bitbucket.org/team/demo"))
        self.c.read.return_value = {}
        menu = Mock(return_value="0")
        repair.repair(self.c, self.job, self.r, menu)
        menu.assert_not_called()
        self.c.read.return_value = {"credentials": []}
        repair.repair(self.c, self.job, self.r, menu)
        menu.assert_called_once()
        self.c.request.assert_not_called()
