"""Offline process restart checks. No SSH or infrastructure operations."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

import skill_ui
import target


class Resume(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)/"docker-setup"
        home = patch("pathlib.Path.home", return_value=Path(tmp.name))
        home.start()
        self.addCleanup(home.stop)
        ssh = patch("shutil.which", return_value="ssh")
        ssh.start()
        self.addCleanup(ssh.stop)

    def test_partial_and_cancel(self):
        with patch("builtins.input", side_effect=["node", "2222", EOFError()]):
            with self.assertRaises(EOFError):
                target.remote(self.folder, "")
        self.assertEqual(target.saved_target(self.folder, "")["port"], "2222")
        self.assertFalse(target.saved_target(self.folder, "other"))
        with patch("builtins.input", side_effect=["", "", "operator", ""]), patch.object(
                target, "identify", return_value=("Linux", "vm")), patch.object(target, "transfer") as send:
            target.remote(self.folder, "")
            send.assert_not_called()
        with patch("builtins.input", side_effect=["R", "", "", "", ""]), patch.object(
                target, "identify", return_value=("Linux", "vm")) as detect, patch(
                "sys.argv", ["cli.py"]), patch.dict(os.environ, {}, clear=True), patch(
                "sys.stdin.isatty", return_value=False):
            target.select_target(self.folder/"scripts/cli.py", Mock())
            self.assertEqual(detect.call_args.args[0][-5:], ["-p","2222","-l","operator","node"])
        self.assertEqual(set(target.saved_target(self.folder, "")), {"host","user","mode","port"})

    def test_reset_and_scope(self):
        target.checkpoint(self.folder, "", "S", "node", "2222", "operator")
        with patch("builtins.input", side_effect=["other", "", ""]):
            target.remote(self.folder, "")
        saved = target.saved_target(self.folder, "")
        self.assertEqual((saved["user"], saved["port"]), ("", "22"))
        with patch("sys.argv", ["cli.py"]), patch.dict(os.environ, {}, clear=True), patch(
                "sys.stdin.isatty", return_value=False), patch("builtins.input", side_effect=["F","X"]):
            target.select_target(self.folder/"scripts/cli.py", Mock())
        self.assertFalse(target.saved_target(self.folder, ""))

    def test_resume_does_not_replay_approval(self):
        rows = [("A",">","Access")]
        with patch.object(skill_ui, "key", side_effect=["A","R","F"]):
            first = skill_ui.UI("docker-setup")
            first.workflow("Docker", rows)
            with patch.object(skill_ui, "TTY", False), patch("builtins.input", side_effect=["jenkins","GRANT"]):
                first.ask("Build account", field="account")
                first.ask("Approval")
            second = skill_ui.UI("docker-setup")
            self.assertEqual(second.workflow("Docker", rows), "A")
            self.assertEqual(second.data, {"action":"A", "account":"jenkins"})
            with self.assertRaises(skill_ui.Jump):
                second.workflow("Docker", rows)
            self.assertEqual(skill_ui.Defaults("docker-setup").data, {})
