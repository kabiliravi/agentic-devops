# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import skill_ai as ai


class Workspace(unittest.TestCase):
    def test_worker_catalog_output(self):
        stdin = Mock(buffer=io.BytesIO(b'{"catalog":true,"token":"fixture"}'))
        stdout = Mock(buffer=io.BytesIO())
        with patch.object(sys, "stdin", stdin), patch.object(sys, "stdout", stdout), \
             patch.object(ai, "copilot_catalog", return_value=[{"id":"mini"}]):
            self.assertEqual(ai.worker(), 0)
        self.assertEqual(ai.json.loads(stdout.buffer.getvalue()), [{"id":"mini"}])

    def test_billing(self):
        self.assertEqual(ai.failure_code(Mock(status_code=429, code="insufficient_quota")), 11)
        self.assertEqual(ai.failure_code(Mock(status_code=429, code="rate_limit_exceeded")), 4)
        with self.assertRaises(ai.CatalogError):
            ai.discover("H", "", "ghp_fixture")

    def test_log_and_recovery(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(ai.help_ui(), "log_folder", return_value=Path(tmp)):
            path = Path(tmp)/"20261227-010101-build-10-0123456789ab.log"
            path.write_text("failure\npassword=sensitive")
            (Path(tmp)/"20261227-010102-0123456789ab.log").write_text("menu")
            with patch("text_editor.edit",side_effect=["edited", ("C","edited"), None]) as edit, \
                 patch.object(ai,"run",return_value=None), patch("builtins.input",return_value=""):
                ai.workspace("jenkins",Path(tmp),"")
            first = edit.call_args_list[0].args[1]
            self.assertIn("failure",first)
            self.assertNotIn("sensitive",first)
            self.assertEqual(edit.call_args_list[1].args[1],"edited")
            self.assertIn("Customize",edit.call_args_list[2].args[0])

    def test_local_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            (base/"SKILL.md").touch()
            (base/"scripts").mkdir()
            (base/"scripts/test_demo.py").write_text("import unittest\nclass Demo(unittest.TestCase):\n def test_ok(self): self.assertTrue(True)\n")
            with patch("builtins.input", side_effect=["1",""]), patch.object(ai.subprocess,"run") as call:
                self.assertEqual(ai.local_test(base),"")
                call.assert_not_called()
            with patch("builtins.input", side_effect=["1","RUN"]):
                self.assertIn("Ran 1 test",ai.local_test(base))

    def test_profile_is_opt_in(self):
        self.assertNotIn("github_token", ai.copilot_options(ai.CLI_LOGIN))
        self.assertFalse(ai.copilot_options("fixture")["use_logged_in_user"])
        self.assertEqual(ai.provider_environment("empty","H","fixture")["USERPROFILE"], "empty")

    def test_inference_probe(self):
        for provider in ("O","H"):
            with patch.object(ai,"discover",return_value=[{"id":"gpt-4.1-mini"}]), patch.object(
                    ai,"request",return_value="OK") as send, patch("builtins.input",side_effect=["T","1","TEST"]):
                self.assertEqual(ai.choose_model(provider,"","fixture","python"),("gpt-4.1-mini",True))
                send.assert_called_once_with("python",provider,"gpt-4.1-mini","fixture","Reply with OK.","")

    def test_cancel_probe(self):
        with patch.object(ai,"discover",return_value=[{"id":"mini"}]), patch.object(
                ai,"request") as send, patch("builtins.input",side_effect=["T","1","","X"]):
            self.assertIsNone(ai.choose_model("O","","fixture","python"))
            send.assert_not_called()

class Defaults(unittest.TestCase):
    def setUp(self):
        self.ui = ai.help_ui()
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))/"shortcuts.json"
        self.enterContext(patch.object(self.ui,"shortcut_file",return_value=self.path))
        self.enterContext(patch("sys.stdin.isatty",return_value=True))
        self.enterContext(patch("sys.stdout.isatty",return_value=True))
        self.enterContext(patch.dict(ai._sessions,clear=True))
        self.enterContext(patch.object(ai,"_rejected",set()))
        ai.remember("O","gpt-6.3-astra","","token","fixture-token")

    def test_shared_settings(self):
        self.ui.save_shortcuts("editor",{"Accept":"ALT+B"})
        self.assertEqual(ai.profile_label(),"OpenAI / gpt-6.3-astra")
        ai.remember("H","model","","cli","fixture-token")
        self.assertEqual(self.ui.preferences()["editor"]["Accept"],"ALT+B")
        self.assertNotIn("fixture-token", self.path.read_text())
        with patch.dict(ai.PROVIDERS,{"O":ai.PROVIDERS["O"]},clear=True):
            self.assertFalse(ai.active_profile())

    def test_silent_resume(self):
        with patch.object(self.ui,"VT",True), patch.object(self.ui,"menu_key",return_value="S") as menu, patch(
                "text_editor.edit",side_effect=lambda title,prompt,limit:prompt), patch(
                "skill_vault.Vault.choose",return_value=("OpenAI","fixture-token")), patch.object(
                ai,"choose_model") as picker, patch.object(ai,"interpreter",return_value="python"), patch.object(
                ai,"request",return_value="done") as send, patch("builtins.input",side_effect=AssertionError):
            result = ai.run("demo",self.path.parent,prepared=("H","go",""))
            self.assertEqual(result[0],"done")
            self.assertEqual(send.call_args.args[1:4],("O","gpt-6.3-astra","fixture-token"))
            picker.assert_not_called()
            menu.assert_called_once()

    def test_rejection_only(self):
        for code in (4,8,11,3):
            with patch.object(ai.subprocess,"run",return_value=Mock(returncode=code)):
                ai.request("exe","O","mini","fixture","hello")
            self.assertEqual(("O","") in ai._rejected,code==3)
        self.assertIn("qa_runsys_io_key",ai.bounded("prefix"+"x"*20000+"qa_runsys_io_key",16000))
