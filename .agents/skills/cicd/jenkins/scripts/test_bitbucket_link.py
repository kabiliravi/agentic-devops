# SPDX-License-Identifier: GPL-3.0-or-later
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

import bitbucket_link as bridge
import git_access
import scm
from controller import Controller, Problem


class Link(unittest.TestCase):
    def setUp(self):
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.ui = Mock(home=self.home, data={})
        self.api = bridge.provider()
        self.api.label_for = Mock(return_value="jenkins-creds")
        self.cloud = Mock(repo="team/repo")
        self.api.login = Mock(return_value=self.cloud)
        self.c = Mock(wraps=None, url="https://jenkins.example", auth=True)
        self.c.parts.scheme = "https"
        self.c.read.side_effect = [{"credentials":[]},{"credentials":[{"id":"jenkins-creds"}]}]
        self.c.request.return_value = (200, {}, b"")
        self.public = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI" + "A"*43 + " jenkins-creds"
        self.gen = self.enterContext(patch.object(bridge, "generate", return_value=(self.public,"private-fixture")))
        self.row = {"key": " ".join(self.public.split()[:2]), "label":"jenkins-creds"}

    def run_setup(self):
        return bridge.setup(self.c,self.api,self.ui,folder="job/team/")

    def test_link(self):
        self.cloud.keys.side_effect = [[],[],[self.row]]
        self.ui.ask.side_effect = ["GENERATE jenkins-creds","ADD team/repo"]
        self.assertEqual(self.run_setup(), ("ssh://git@bitbucket.org/team/repo.git","jenkins-creds"))
        self.assertEqual(self.c.request.call_args.args[0],
                         "job/team/credentials/store/folder/domain/_/createCredentials")
        xml = ET.fromstring(self.c.request.call_args.kwargs["body"])
        self.assertEqual(xml.findtext("username"),"git")
        self.assertEqual(xml.findtext("privateKeySource/privateKey"),"private-fixture")
        self.assertEqual(self.cloud.request.call_args.args[1]["key"], self.public)
        for value in [self.out.getvalue(), str(self.cloud.mock_calls), str(self.ui.mock_calls),
                      next(self.home.glob("*.pub")).read_text()]:
            self.assertNotIn("private-fixture",value)

    def test_resume(self):
        self.ui.ask.side_effect = ["GENERATE jenkins-creds","","RESUME","ADD team/repo"]
        self.cloud.keys.side_effect = [[],[],[],[self.row]]
        self.assertIsNone(self.run_setup())
        self.c.read.side_effect = [{"credentials":[{"id":"jenkins-creds"}]}]
        self.assertTrue(self.run_setup())
        self.gen.assert_called_once()
        self.c.request.assert_called_once()
        self.cloud.request.assert_called_once()

    def test_no_overwrite(self):
        self.cloud.keys.return_value = [self.row]
        with self.assertRaises(Problem):
            self.run_setup()
        with self.assertRaises(Problem):
            self.run_setup()
        self.gen.assert_not_called()
        self.c.request.assert_not_called()
        self.cloud.request.assert_not_called()

    def test_unverified_jenkins(self):
        self.ui.ask.return_value = "GENERATE jenkins-creds"
        self.cloud.keys.return_value = []
        self.c.read.side_effect = [{"credentials":[]},{"credentials":[]}]
        with self.assertRaises(Problem):
            self.run_setup()
        self.cloud.request.assert_not_called()

    def test_security(self):
        c = Controller("http://jenkins.example")
        c.http_opt_in = True
        with self.assertRaises(Problem):
            bridge.secure(c)
        bridge.secure(Controller("http://127.0.0.1:18080"))
        for value in ("other.org/team/repo", "https://bitbucket.org@other.org/team/repo", "team/../repo"):
            with self.assertRaises(self.api.KeyProblem):
                self.api.repository(value)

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
