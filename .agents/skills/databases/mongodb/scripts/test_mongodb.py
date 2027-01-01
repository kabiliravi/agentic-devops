import unittest
from unittest.mock import Mock, patch
import preflight as p


class MongoTests(unittest.TestCase):
    def test_reuse(self):
        self.assertEqual(p.proposal(("server", "shell", False, True, True, True)), [])

    def test_conflict(self):
        with self.assertRaises(ValueError):
            p.proposal((None, "shell", False, True, False, False))

    @patch("preflight.platform.system", return_value="Windows")
    @patch("preflight.subprocess.run")
    @patch("preflight.ctypes")
    @patch("preflight.inspect_host", return_value=(__file__, None, False, False, False, True))
    def test_cancel_and_failure(self, inspect, ctypes, run, system):
        ui = Mock(data={})
        with patch("builtins.input", return_value=""):
            p.setup(ui)
        run.assert_not_called()
        run.return_value.returncode = 1
        with patch("builtins.input", return_value="APPLY"):
            p.setup(ui)
        run.assert_called_once_with(["sc.exe", "start", "MongoDB"])
        ui.remember.assert_called_once_with("pending", True)
