import io
import unittest
from unittest.mock import patch
import terminal


class LineEditing(unittest.TestCase):
    def ask(self, keys, expected, **options):
        with (patch.object(terminal, "LIVE", True),
              patch.object(terminal, "key", side_effect=keys),
              patch("sys.stdout", new_callable=io.StringIO) as output,
              patch.object(output, "isatty", return_value=True)):
            self.assertEqual(terminal.ask("Name > ", **options), expected)
            return output.getvalue()

    def test_edit_default(self):
        self.ask(["tab", "left", "delete", "X", "home", "right", "bs", "A", "enter"],
                 "AbX", completion="abc")

    def test_secret(self):
        shown = self.ask([*"secret", "left", "X", "enter"], "secreXt", secret=True)
        self.assertNotIn("secret", shown)

    def test_shortcuts(self):
        with patch.object(terminal, "command") as action:
            self.ask(["a", "\x07", "b", "enter"], "ab")
            action.assert_called_once_with("logs")
        self.ask(["J"], "J", single=True)
