# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

import deploy_key
import git_access
import scm
import workflow


class GitAccessTests(unittest.TestCase):
    def setUp(self):
        self.out = io.StringIO()
        self.enterContext(redirect_stdout(self.out))

    def test_live_git_access_arrow_navigation(self):
        import menus
        with patch.object(self.out, "isatty", return_value=True), patch.object(
                menus.ui, "LIVE", True), patch.object(menus.ui, "key", side_effect=["down", "enter"]), patch.object(
                menus, "session", restore={}, scope={}), patch.object(menus.ui, "history", []), patch.object(
                menus.ui, "pending", []), patch.object(menus.logbook, "event"):
            result = menus.menu("Git access", {"E": "Explorer", "B": "Bitbucket", "0": "Back"})
            self.assertEqual(result, "B")

    def test_explorer_returns_to_git_access(self):
        menu = Mock(side_effect=["E", "0"])
        with patch.object(git_access.terminal, "run_external", return_value=Mock(returncode=0)) as run:
            git_access.guide(menu)
        self.assertEqual(menu.call_count, 2)
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[-1], "--api")
        self.assertEqual(Path(cmd[-2]).parts[-3:], ("bitbucket", "scripts", "cli.py"))

    def test_link_to_ssh(self):
        url = "https://bitbucket.org/example/demo/src/master/ci/build.Jenkinsfile"
        with patch("builtins.input", side_effect=["", "", "G", "1", "0", "4", "", "demo-read"]):
            body = scm.scm_pipeline(Mock(), "", url, workflow.menu)
        xml = ET.fromstring(body)
        self.assertEqual(xml.findtext(".//url"), "ssh://git@bitbucket.org/example/demo.git")
        self.assertEqual(xml.findtext(".//credentialsId"), "demo-read")
        self.assertEqual(xml.findtext("definition/scriptPath"), "ci/build.Jenkinsfile")
        self.assertEqual(xml.findtext(".//hudson.plugins.git.BranchSpec/name"), "*/master")
        self.assertIn("SSH Username with private key", self.out.getvalue())

    def test_ssh_urls(self):
        self.assertEqual(scm.parse_source("git@example.org:team/app.git")[0],
                         "ssh://git@example.org/team/app.git")
        self.assertEqual(git_access.ssh_url("ssh://git@example.org:2222/team/app.git"),
                         "ssh://git@example.org:2222/team/app.git")
        for url in ["ssh://git:pw@example.org/team/app", "git@-bad:foo", "git@example.org:x/../y",
                    "git@example.org:a?token=t", "ssh://git@example.org:88888/a"]:
            with self.assertRaises(workflow.Problem):
                git_access.ssh_url(url)

    def test_remote_probe_then_cancel(self):
        with patch("builtins.input", side_effect=["ci", "operator", "", "", "", ""]), \
                patch("subprocess.run", return_value=Mock(returncode=0)) as run:
            self.assertFalse(git_access.remote_setup())
        run.assert_called_once()
        self.assertIn("StrictHostKeyChecking=yes", run.call_args.args[0])
        self.assertNotIn("sudo", run.call_args.args[0][-1])

    def test_operator_session(self):
        with patch("builtins.input", side_effect=["ci", "operator", "", "n", "", "RUN operator@ci"]), \
                patch("subprocess.run", return_value=Mock(returncode=0)) as run:
            self.assertTrue(git_access.remote_setup())
        self.assertEqual(run.call_count, 2)
        self.assertIn("sudo -H -u jenkins", run.call_args.args[0][-1])
        self.assertIn("ForwardAgent=no", run.call_args.args[0])

    def test_unresolved_host_retries_with_controller_ip(self):
        answers = ["vm", "operator", "2222", "", "", "", "RUN operator@192.0.2.1"]
        with patch("builtins.input", side_effect=answers), patch.object(git_access.session, "remember") as save, patch(
                "subprocess.run", side_effect=[Mock(returncode=i) for i in (255, 0, 0)]) as run:
            self.assertTrue(git_access.remote_setup("192.0.2.1"))
        save.assert_any_call("ssh_host", "192.0.2.1")
        for call in run.call_args_list[1:]:
            self.assertIn("operator@192.0.2.1", call.args[0])
            self.assertIn("2222", call.args[0])
            self.assertIn("StrictHostKeyChecking=yes", call.args[0])

    def test_missing_helper_restores_console_before_redirect(self):
        with patch("builtins.input", side_effect=["vm", "operator", "", "", ""]), patch(
                "subprocess.run", return_value=Mock(returncode=42)), patch("terminal.refresh") as refresh:
            self.assertEqual(git_access.remote_setup(), "B")
            refresh.assert_called_once()

    def test_terminal_restored_on_ssh_exception(self):
        with patch("subprocess.run", side_effect=OSError), patch("terminal.refresh") as refresh:
            with self.assertRaises(OSError):
                git_access.terminal.run_external(["ssh"])
            refresh.assert_called_once()

    def test_no_key(self):
        for answers in (["K", ""], ["K", "missing.pub", ""], ["K", "!", "P"]):
            with patch("builtins.input", side_effect=answers), patch("subprocess.run") as run:
                self.assertEqual(git_access.cache_operator_key(), answers[-1] or None)
                run.assert_not_called()

    def test_redirect(self):
        client = Mock()
        with patch.object(git_access, "remote_setup", return_value="B"), patch("bitbucket_link.link", return_value=True) as link:
            git_access.guide(Mock(side_effect=["2"]), client)
            link.assert_called_once_with(client)

    def test_identity_without_agent(self):
        with patch("builtins.input", side_effect=["I", __file__]), patch("subprocess.run") as run:
            self.assertEqual(git_access.cache_operator_key(), Path(__file__).resolve())
            run.assert_not_called()

    def test_agent_ttl(self):
        with patch("builtins.input", side_effect=["K", __file__, ""]), patch("subprocess.run", return_value=Mock(returncode=0)) as run:
            git_access.cache_operator_key()
        self.assertEqual(run.call_args.args[0][:2], ["ssh-add", "-t"])
        self.assertGreater(int(run.call_args.args[0][2]),27*86400)

    def test_deploy_key(self):
        def fake_keygen(args, **kwargs):
            p = Path(args[-1])
            p.write_text("private-fixture")
            p.with_suffix(".pub").write_text("ssh-ed25519 AAAA demo")
            return Mock(returncode=0)

        c = Mock(url="http://127.0.0.1:8080")
        c.read.side_effect = [{"credentials": []}, {"credentials": [{"id": "demo"}]}]
        c.request.return_value = (200, {}, b"")
        with patch("builtins.input", return_value="GENERATE demo"), patch("subprocess.run", side_effect=fake_keygen) as run:
            deploy_key.provision(c, "job/team/", "demo")
        self.assertFalse(Path(run.call_args.args[0][-1]).exists())
        self.assertNotIn("private-fixture", self.out.getvalue())
        self.assertIn("ssh-ed25519 AAAA demo", self.out.getvalue())
        self.assertEqual(c.request.call_args.args[0], "job/team/credentials/store/folder/domain/_/createCredentials")
        root = ET.fromstring(c.request.call_args.kwargs["body"])
        self.assertEqual(root.findtext("privateKeySource/privateKey"), "private-fixture")
        self.assertEqual(root.findtext("username"), "git")

    def test_no_generation_without_confirmation(self):
        c = Mock(url="https://example.org")
        c.read.return_value = {"credentials": []}
        with patch("builtins.input", return_value=""), patch("subprocess.run") as run, \
                self.assertRaises(workflow.Problem):
            deploy_key.provision(c, "", "demo")
        run.assert_not_called()
        c.request.assert_not_called()
