import unittest
from unittest.mock import Mock, patch
import preflight as p


class MongoTests(unittest.TestCase):
    def test_remote_menu_needs_no_python_setup(self):
        import io, runpy, sys
        from pathlib import Path
        from contextlib import redirect_stdout
        script = str(Path(__file__).with_name('cli.py'))
        output = io.StringIO()
        with patch.object(sys,'argv',[script,'--on-target']), patch('runtime.UI') as ui, redirect_stdout(output):
            ui.return_value.workflow.side_effect = EOFError
            runpy.run_path(script,run_name='__main__')
        actions = dict((k,label) for k,_,label in ui.return_value.workflow.call_args.args[1])
        self.assertIn('MongoDB setup',actions['M'])
        self.assertNotIn('Y',actions)
        self.assertNotIn('Run prerequisite setup',output.getvalue())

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
