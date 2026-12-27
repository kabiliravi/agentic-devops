"""Exercise provider selection and the disclosure boundary offline."""
import io
import os
import sys
import json
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import Mock, patch, AsyncMock

import skill_ai as ai


class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(ai,"discover",return_value=[{"id":"model","rate":0}]))
        self.log = self.enterContext(redirect_stdout(io.StringIO()))
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.guide = self.folder/"SKILL.md"
        self.guide.write_text("example", encoding="utf8")

    def test_offer_before_send_and_cancel(self):
        with patch("builtins.input", side_effect=["H", "", "X"]), patch(
                "skill_vault.Vault") as vault, patch.object(ai, "interpreter", return_value="python"), patch.object(
                ai.getpass, "getpass", return_value="dummy-copilot"), patch.object(ai,"request") as request:
            vault.return_value.choose.return_value = None
            vault.return_value.mode = "offer"
            ai.run("demo", self.folder)
            vault.return_value.verified.assert_called_once_with("GitHub Copilot", "dummy-copilot")
            request.assert_not_called()
        self.assertNotIn("dummy-copilot",self.log.getvalue())

    def test_tab_requires_enter(self):
        import skill_ui as ui
        with patch.object(ui, "TTY", True), patch.object(ui, "key", side_effect=["B","TAB","ENTER"]) as keys:
            self.assertEqual(ui.UI.ask(Mock(data={}),"Type B owner/project to approve this step only"),"B owner/project")
            self.assertEqual(keys.call_count,3)

    def test_failure_codes(self):
        self.assertEqual(ai.failure_code(PermissionError("authentication rejected")),3)
        self.assertEqual(ai.failure_code(TimeoutError()),7)
        self.assertEqual(ai.failure_code(ConnectionError()),8)

    def test_review_before_sending_and_saving(self):
        with patch("builtins.input", side_effect=["O", "", "H", "failed", "token=fixture", "", "cancel"]), patch(
                "skill_vault.Vault") as vault, patch.object(ai, "interpreter", return_value="python"), patch.object(
                ai, "request") as request:
            vault.return_value.choose.return_value = ("OpenAI", "fake-token")
            ai.run("demo", self.folder)
            request.assert_not_called()
            vault.return_value.verified.assert_not_called()
        self.assertNotIn("fixture", self.log.getvalue())
        self.assertNotIn("fake-token", self.log.getvalue())

    def test_customization_draft(self):
        with patch("builtins.input", side_effect=["G", "model", "C", "improve", "1", "SEND", "DRAFT", "X"]), patch(
                "skill_vault.Vault") as vault, patch.object(ai, "interpreter", return_value="python"), patch.object(
                ai, "ROOT", self.folder/"private"), patch.object(ai, "request", return_value="proposal") as call:
            vault.return_value.choose.return_value = ("Gemini", "dummy-key")
            ai.run("demo", self.folder)
            vault.return_value.verified.assert_called_once_with("Gemini", "dummy-key")
            self.assertIn("example", call.call_args.args[4])
            self.assertEqual(next((ai.ROOT/"drafts").glob("*.md")).read_text(), "proposal")
        self.assertEqual(self.guide.read_text(), "example")

    def test_tokens_not_in_argv_or_environment(self):
        response = Mock(returncode=0, stdout=b'{"reply":"example-key"}')
        with patch.dict(os.environ, OPENAI_API_KEY="example-key", LANGCHAIN_TRACING_V2="true"), patch(
                "subprocess.run", return_value=response) as run:
            self.assertEqual(ai.request("python","O","demo","example-key","hello"), "[redacted]")
            self.assertNotIn("example-key", str(run.call_args.args))
            self.assertNotIn("example-key", str(run.call_args.kwargs["env"]))
            self.assertNotIn("LANGCHAIN_TRACING_V2", run.call_args.kwargs["env"])
            self.assertEqual(json.loads(run.call_args.kwargs["input"])["prompt"], "hello")
            response.returncode = 3
            self.assertIsNone(ai.request("python","O","demo","example-key","hello"))
        self.assertNotIn("example-key", self.log.getvalue())

    def test_install_requires_approval(self):
        with patch("builtins.input", return_value=""), patch("subprocess.run",return_value=Mock(returncode=1)) as run, patch.object(
                ai,"ROOT",self.folder):
            self.assertIsNone(ai.interpreter("C"))
            for call in run.call_args_list:
                self.assertNotIn("pip",call.args[0])

    def test_menu_returns_to_skill(self):
        import skill_ui
        with patch("skill_ui.key",side_effect=["@", "D"]), patch.object(ai,"help_session") as help_menu:
            ui = object.__new__(skill_ui.UI)
            ui.slug, ui.api = "java", None
            self.assertEqual(ui.menu("Java", [("D",">","Discover")]), "D")
            help_menu.assert_called_once_with("java")

    def test_dispatch(self):
        runnable = Mock()
        runnable.RunnableLambda.side_effect = lambda fn: Mock(invoke=fn)
        with patch.dict(sys.modules, {"langchain_core.runnables": runnable}):
            for code, (_, _, _, cls, model, _) in ai.PROVIDERS.items():
                module = Mock()
                if cls:
                    getattr(module, cls).return_value.invoke.return_value.text = "ok"
                with patch.object(ai, "agent", AsyncMock(return_value="ok")), patch.object(
                        ai.importlib, "import_module", return_value=module):
                    self.assertEqual(ai.invoke(code, model, "dummy", "test", "8000" if code=="L" else "example"), "ok")

    def test_clean_and_ship(self):
        sample = "Authorization: Bearer sensitive\nhttps://name:sensitive@example.org\n-----BEGIN OPENSSH PRIVATE KEY-----\nsensitive"
        self.assertNotIn("sensitive", ai.clean(sample))
        root = Path(__file__).resolve().parents[1]
        for guide in root.rglob("SKILL.md"):
            self.assertEqual((guide.parent/"scripts/skill_ai.py").read_text("utf8"), Path(ai.__file__).read_text("utf8"))
