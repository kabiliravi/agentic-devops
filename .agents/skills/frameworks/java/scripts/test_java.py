import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cli


class Checks(unittest.TestCase):
    def test_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(cli.inspect_project(root), [])
            for name in ("pom.xml", "build.gradle.kts", "gradlew.bat"):
                (root / name).touch()
            self.assertEqual(cli.inspect_project(root), ["Maven", "Gradle", "Gradle wrapper"])
        with self.assertRaises(ValueError):
            cli.inspect_project(root)

    @patch("cli.shutil.which", return_value=None)
    def test_missing(self, which):
        with self.assertRaisesRegex(ValueError, "Missing java"):
            cli.verify()

    @patch("cli.shutil.which", side_effect=lambda name: name)
    @patch("cli.run", side_effect=['openjdk version "17"', "javac 21"])
    def test_mismatch(self, run, which):
        with self.assertRaisesRegex(ValueError, "Different major"):
            cli.verify(True)
        self.assertEqual(run.call_count, 2)

    @patch("cli.shutil.which", side_effect=lambda name: name)
    @patch("cli.run", side_effect=['java version "1.8.0"', "javac 1.8.0", "", "JAVA_OK"])
    def test_probe_cleanup(self, run, which):
        cli.verify(True)
        self.assertFalse(Path(run.call_args.args[2]).exists())

    def test_cancel(self):
        workflow = cli.UI.workflow
        with patch("cli.UI") as ui:
            ui.return_value.workflow.side_effect = lambda *a: workflow(ui.return_value, *a)
            self.check_cancel(ui)

    def check_cancel(self, ui):
        ui.return_value.menu.side_effect = ["P", EOFError()]
        ui.return_value.ask.side_effect = cli.Jump("BACK")
        with self.assertRaises(EOFError):
            cli.main()
        ui.return_value.remember.assert_called_once_with("action", "P")
