import io
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
import skill_ui as ui


class MenuNavigation(unittest.TestCase):
    def setUp(self):
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(ui, "TTY", True))
        self.enterContext(patch.object(ui, "VT", True))
        self.menu = ui.UI.__new__(ui.UI)
        self.menu.api = None
        self.menu.trace = False
        self.rows = [("A", ">", "First"), ("B", ">", "Second")]

    def test_cycle_partial_and_edit(self):
        with patch.object(ui,'key',side_effect=['a','TAB','TAB','LEFT','DEL','X','ENTER']):
            self.assertEqual(self.menu.ask('Pick',suggest=['Alpha','Alps','Beta']), 'AlpX')
        with patch.object(ui,'key',side_effect=['TAB','TAB','ENTER']):
            self.assertEqual(self.menu.ask('M merge | R replace | Enter cancel'), 'R')
        with patch.object(ui,'key',side_effect=['n','e','TAB','ENTER']):
            self.assertEqual(self.menu.ask('Type NEW demo to restore',suggest='NEW demo'), 'NEW demo')
        with patch.object(ui,'key',side_effect=['z','TAB','ENTER']):
            self.assertEqual(self.menu.ask('Pick',suggest=['Alpha','Beta']), 'z')

    def test_complete_gap_or_preserve_tail(self):
        for tail,expected in [('c','abc'),('x','ax')]:
            with patch.object(ui,'key',side_effect=['a',tail,'LEFT','TAB','ENTER']):
                self.assertEqual(self.menu.ask('Value',default='abc'),expected)

    def test_folder_matches(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)/'backup'
            folder.mkdir()
            (Path(directory)/'back.txt').touch()
            keys = [*str(folder)[:-2],'TAB','ENTER']
            with patch.object(ui,'key',side_effect=keys):
                self.assertEqual(self.menu.ask('Absolute backup folder'),str(folder))

    def test_single_line_editing(self):
        keys = [*'test-0','LEFT','DEL','1','HOME','RIGHT','BS','t','END','2','ENTER']
        with patch.object(ui,'key',side_effect=keys):
            self.assertEqual(self.menu.ask('Collection'), 'test-12')
        with patch.object(ui,'key',side_effect=['TAB','LEFT','BS','x','ENTER']):
            self.assertEqual(self.menu.ask('Name',default='abc'), 'axc')

    def test_hidden_line_editing(self):
        with patch.object(ui,'key',side_effect=[*'private','LEFT','X','ENTER']):
            self.assertEqual(self.menu.ask('Password',secret=True), 'privatXe')
        self.assertNotIn('privat',self.output.getvalue())

    def test_long_line_scroll(self):
        with patch.object(ui.shutil,'get_terminal_size',return_value=os.terminal_size((16,24))):
            keys = iter([*'abcdefghijklmnopqrstuvwxyz','UP','DEL','DOWN','!','ENTER'])
            self.assertEqual(ui.input_line('> ',keys.__next__)[0],'bcdefghijklmnopqrstuvwxyz!')

    def choose(self, *keys):
        with patch.object(ui, "key", side_effect=keys):
            return self.menu.menu("Demo", self.rows)

    def test_help_preserves_selection(self):
        self.assertEqual(self.choose("DOWN", "?", "PGDN", "Q", "ENTER"), "B")
        self.assertIn("READ ONLY", self.output.getvalue())
        self.assertIn("Second", self.output.getvalue())

    def test_provider_guides(self):
        import skill_ai
        with patch.object(ui, "show_help") as viewer:
            for code, provider in skill_ai.PROVIDERS.items():
                ui.provider_help(code)
                text = viewer.call_args.args[1]
                self.assertIn(provider[0], text)
                self.assertIn("https://", text)
                self.assertNotIn("## Menu controls", text)
                self.assertNotIn("### [", text)
        with patch.object(ui, "key", side_effect=["?", "Q", "X"]), patch.object(skill_ai, "interpreter") as setup:
            skill_ai.run("demo", None)
            setup.assert_not_called()

    def test_hidden_question_mark_is_never_sent(self):
        import skill_ai
        with patch.object(ui, "key", side_effect=["O", "Q"]), patch("builtins.input", return_value=""), \
                patch.object(skill_ai, "interpreter", return_value="test"), \
                patch("skill_vault.Vault") as vault, patch("getpass.getpass", side_effect=["?", ""]) as ask:
            vault.return_value.choose.return_value = None
            skill_ai.run("demo", None)
            self.assertEqual(ask.call_count, 2)
            self.assertIn("AI credentials O", self.output.getvalue())

    def test_enter_and_shortcuts(self):
        self.assertEqual(self.choose("DOWN", "ENTER"), "B")
        self.assertEqual(self.choose("DOWN", "UP", "ENTER"), "A")
        self.assertEqual(self.choose("DOWN", "a"), "A")
        self.assertIn("> ", self.output.getvalue())

    def test_footer_navigation(self):
        with self.assertRaises(ui.Jump) as back:
            self.choose("END", "UP", "UP", "ENTER")
        self.assertEqual(str(back.exception), "BACK")
        self.assertEqual(self.choose("DOWN", "DOWN", "ENTER", "b"), "B")
        self.assertTrue(self.menu.trace)

    def test_short_terminal(self):
        rows = [(str(i), ">", "Example") for i in range(30)]
        read = iter(["pgdn", "down", "enter"])
        with patch("shutil.get_terminal_size", return_value=os.terminal_size((40, 9))):
            self.assertEqual(ui.menu_key("Test", rows, read.__next__, "1"), "6")
        self.assertIn("7/30", self.output.getvalue())


class SuggestedValues(unittest.TestCase):
    def test_tab_needs_enter_and_blank_never_approves(self):
        app=ui.UI.__new__(ui.UI)
        with patch.object(ui,"TTY",True), patch.object(ui,"key",side_effect=[
                "ENTER","v","TAB","ENTER","TAB","ENTER","TAB","ENTER","TAB","ENTER"]):
            self.assertEqual(app.ask("Confirm host",suggest="vm01"),"")
            self.assertEqual(app.ask("Confirm host",suggest="vm01"),"vm01")
            self.assertEqual(app.ask("Login",default="operator"),"operator")
            self.assertEqual(app.ask("Type INSTALL vm01 to install"),"INSTALL vm01")
            self.assertEqual(app.ask("Password",secret=True,suggest="ignored"),"")
