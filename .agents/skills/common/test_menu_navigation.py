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

    def choose(self, *keys):
        with patch.object(ui, "key", side_effect=keys):
            return self.menu.menu("Demo", self.rows)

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
