import unittest
from unittest.mock import Mock, patch

import setup_jdk as setup


class Installer(unittest.TestCase):
    def test_platforms(self):
        with patch.object(setup.shutil, "which", return_value="apt-get"):
            self.assertIn("openjdk-21-jdk", setup.command("21", "Linux"))
        self.assertIn("temurin@17", setup.command("17", "Darwin"))
        self.assertIn("EclipseAdoptium.Temurin.25.JDK", setup.command("25", "Windows"))
        with self.assertRaises(ValueError):
            setup.command("21 --force", "Linux")

    def simulate(self, answers, inventories, fail=False):
        ui, verify = Mock(), Mock()
        ui.ask.side_effect = answers
        with patch.object(setup.platform, "node", return_value="lab"), patch.object(setup, "inventory", side_effect=inventories), patch.object(
            setup.platform, "system", return_value="Windows"
        ), patch.object(setup.shutil, "which", return_value="winget"), patch.object(
            setup.sys.stdin, "isatty", return_value=True
        ), patch.object(setup.subprocess, "run") as run:
            if fail:
                run.side_effect = OSError()
                with self.assertRaises(OSError):
                    setup.install(ui, verify)
            else:
                setup.install(ui, verify)
        return ui, run, verify

    def test_existing_and_cancel(self):
        self.simulate(["21"], [[("jdk", "21.0.2", True)]])[1].assert_not_called()
        self.simulate(["21", "no"], [[]])[1].assert_not_called()

    def test_install(self):
        ui, run, verify = self.simulate(["21", "INSTALL"], [[], [("jdk", "21", True)]])
        run.assert_called_once_with(setup.command("21", "Windows"), check=True, timeout=1200)
        ui.remember.assert_called_with("pending", "")
        verify.assert_called_once_with(True, "21")

    def test_failure_pending(self):
        ui, run, verify = self.simulate(["21", "INSTALL"], [[]], True)
        ui.remember.assert_called_once_with("pending", "21")
        verify.assert_not_called()
