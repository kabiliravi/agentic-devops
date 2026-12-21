import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import repository
import setup_tools as setup
import workflow


class SetupTests(unittest.TestCase):
    @patch("setup_tools.plan", return_value=["pkg", "install", "test"])
    @patch("setup_tools.subprocess.run")
    def test_cancel(self, run, plan):
        with patch("builtins.input", side_effect=["INSTALL other", ""]):
            self.assertFalse(setup.setup("git"))
        run.assert_not_called()

    @patch("setup_tools.refresh")
    @patch("setup_tools.locate", return_value="/example/git")
    @patch("setup_tools.plan", return_value=["pkg", "install", "git"])
    @patch("setup_tools.subprocess.run")
    def test_confirm_and_check(self, run, plan, locate, refresh):
        run.return_value.returncode = 0
        with patch("builtins.input", return_value="INSTALL git"):
            self.assertTrue(setup.setup("git"))
        run.assert_called_once_with(plan.return_value)
        refresh.assert_called_once()
        locate.assert_called_once_with("git")

    def test_role_tools(self):
        self.assertNotIn("VBoxManage", setup.tools("client"))
        self.assertIn("VBoxManage", setup.tools("host"))
        self.assertIn("mysql", setup.tools("guest"))

    @unittest.skipIf(os.name == "nt", "Unix package managers")
    @patch("setup_tools.shutil.which", side_effect=lambda x: "/bin/" + x)
    @patch("setup_tools.os.geteuid", return_value=0)
    def test_package_mapping(self, uid, which):
        for pkg, tool, expected in [("dnf", "ssh", "openssh-clients"),
                                    ("apt-get", "fuser", "psmisc"),
                                    ("brew", "psql", "libpq"), ("pkg", "git", "git")]:
            with patch("setup_tools.manager", return_value=pkg):
                self.assertEqual(setup.plan(tool)[-1], expected)
                self.assertEqual(setup.plan("random"), [])

    @patch("repository.git", return_value="unexpected")
    def test_wrong_remote(self, git):
        with self.assertRaises(ValueError):
            repository.origin(Path.cwd())

    @patch("repository.git")
    def test_cancel_clone(self, git):
        with tempfile.TemporaryDirectory() as tmp, patch("repository.Path.home", return_value=Path(tmp)), \
                patch("builtins.input", side_effect=["1", ""]):
            self.assertIsNone(repository.clone())
        git.assert_not_called()

    @patch("workflow.setup_tools.locate", return_value=None)
    @patch("workflow.setup_tools.setup", return_value=False)
    def test_missing_dependency_blocks_change(self, setup_tool, locate):
        self.assertFalse(workflow.prerequisites("create"))
        setup_tool.assert_called_once_with("VBoxManage")

    @unittest.skipIf(os.name == "nt", "Unix bootstrap")
    def test_no_python(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("dirname", "uname"):
                (Path(tmp)/name).symlink_to(setup.shutil.which(name))
            result = subprocess.run(["/bin/sh", str(setup.HERE.parent/"start.sh")],
                                    env=dict(os.environ, PATH=tmp), input="3\n0\n",
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0)
            self.assertIn("Download and install Python", result.stdout)
            self.assertIn("python.org/downloads", result.stdout)

    def test_top_menu(self):
        with patch("sys.argv", ["workflow.py"]), patch("workflow.utility") as util, \
                patch("workflow.run", return_value=True) as run, \
                patch("builtins.input", side_effect=["t", "g", "3", "0"]):
            workflow.main()
        self.assertEqual([call.args[0] for call in util.call_args_list], ["t", "g"])
        run.assert_called_once_with("client", home_menu=True)

    @patch("repository.review")
    @patch("repository.origin")
    @patch("repository.git")
    def test_no_unrelated_staging(self, git, origin, review):
        git.return_value = "private/other"
        with self.assertRaises(ValueError):
            repository.publish(Path.cwd())
        self.assertFalse(any(call.args[1] in ("commit", "push", "add") for call in git.call_args_list))
