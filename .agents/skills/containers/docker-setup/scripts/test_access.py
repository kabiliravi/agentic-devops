"""Offline Linux account and service simulations, including Windows development."""
import io
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
import zipfile

import access
import cli
import preflight
import target


class Access(unittest.TestCase):
    def setUp(self):
        self.ui = Mock(data={})
        for name, value in [("os.geteuid", 1000), ("sys.stdin.isatty", True)]:
            p = patch(name, return_value=value, create=True)
            p.start()
            self.addCleanup(p.stop)

    @patch("access.run")
    @patch("access.member", return_value=False)
    @patch("access.probe", return_value="denied")
    def test_redirected_or_unexpected_socket(self, probe, member, run):
        self.ui.ask.return_value = "GRANT"
        with patch("sys.stdin.isatty", return_value=False):
            self.assertFalse(access.check_user(self.ui, "jenkins", 998))
        self.assertFalse(access.check_user(self.ui, "jenkins", None))
        self.ui.ask.assert_not_called()
        run.assert_not_called()

    def test_bundle(self):
        archive = target.bundle(Path(__file__).resolve().parents[1])
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            self.assertIn("scripts/access.py", z.namelist())
            self.assertNotIn("scripts/test_access.py", z.namelist())

    @patch("preflight.shutil.which", return_value=None)
    @patch("preflight.Path.is_file", return_value=True)
    def test_outside_path(self, *args):
        self.assertEqual(preflight.daemon_path(), "/usr/sbin/dockerd")

    @patch("cli.plan", return_value=["apt-get", "install", "docker.io"])
    @patch("cli.run", return_value=(0, ""))
    @patch("cli.discover", return_value="/usr/bin/docker")
    @patch("cli.service", return_value="active")
    @patch("cli.verify", side_effect=[False, True])
    def test_install_succeeded_access_denied(self, *args):
        self.ui.ask.side_effect = ["APPLY", ""]
        cli.change(self.ui, "I", None)
        self.ui.remember.assert_called_with("pending", "")

    @patch("access.run")
    def test_denial_and_sudo_failure(self, run):
        run.side_effect = [(1, "permission denied /var/run/docker.sock"),
                           (1, "sudo: permission denied"), (0, "26.1.5")]
        self.assertEqual(access.probe("jenkins"), "denied")
        self.assertEqual(access.probe("jenkins"), "unknown")
        self.assertEqual(access.probe(None), "ok")

    @patch("access.account", return_value="jenkins")
    @patch("access.socket_group", return_value=998)
    @patch("access.member", return_value=False)
    @patch("access.probe", return_value="denied")
    @patch("access.run", return_value=(0, ""))
    def test_grant(self, run, probe, member, group, user):
        self.ui.ask.return_value = ""
        self.assertFalse(access.check_user(self.ui, "jenkins", 998))
        run.assert_not_called()
        self.ui.ask.return_value = "GRANT"
        self.assertFalse(access.check_user(self.ui, "jenkins", 997))
        run.assert_not_called()
        probe.side_effect = ["denied", "ok"]
        member.side_effect = [False, False, True]
        self.assertTrue(access.check_user(self.ui, "jenkins", 998))
        run.assert_called_once_with("sudo", "-n", "--", "/usr/sbin/usermod", "-aG", "docker", "jenkins")
        self.ui.remember.assert_called_with("pending", "")

    @patch("access.probe")
    @patch("access.socket_group", return_value=998)
    @patch("access.unit", return_value=("jenkins", "55"))
    @patch("access.live_group", return_value=False)
    @patch("access.member", return_value=True)
    @patch("access.run", return_value=(0, ""))
    def test_restart(self, run, member, live, unit, group, probe):
        self.ui.ask.return_value = ""
        access.refresh(self.ui, "jenkins", 998)
        run.assert_not_called()
        self.ui.ask.return_value = "IDLE"
        access.refresh(self.ui, "other", 998)
        run.assert_not_called()
        live.side_effect = [False, True]
        unit.side_effect = [("jenkins", "55"), ("jenkins", "55"), ("jenkins", "57")]
        access.refresh(self.ui, "jenkins", 998)
        probe.assert_called_once_with("jenkins")
        self.ui.remember.assert_called_with("pending", "")

    @patch("access.run", return_value=(0, "Hello from Docker!"))
    def test_smoke(self, run):
        self.ui.ask.return_value = ""
        access.smoke(self.ui, "jenkins")
        run.assert_not_called()
        self.ui.ask.return_value = "RUN"
        access.smoke(self.ui, "jenkins")
        self.assertIn("--rm", run.call_args.args)
        self.assertIn("jenkins", run.call_args.args)
        self.ui.remember.assert_called_with("pending", "")
        run.return_value = (125, "registry rate limit")
        access.smoke(self.ui, "jenkins")
        self.ui.event.assert_called_with("container_failed")
        self.ui.remember.assert_called_with("pending", "")
        run.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            access.smoke(self.ui, "jenkins")
        self.ui.remember.assert_called_with("pending", "smoke")

    @patch.dict("os.environ", {}, clear=True)
    @patch("access.report", return_value=("alice", "jenkins", 998))
    @patch("access.Path.exists", return_value=False)
    @patch("access.Path.is_file", return_value=True)
    @patch("access.service", return_value="active")
    @patch("access.verify", return_value=False)
    @patch("access.account", return_value="jenkins")
    @patch("access.member", return_value=False)
    @patch("access.refresh")
    @patch("access.run")
    def test_wizard(self, run, refresh, *args):
        self.ui.ask.side_effect = ["jenkins", "CHECK", "RUN"]
        run.side_effect = [(0, "default"), (0, ""), (0, "26"), (0, "26"), (0, "26"),
                           (0, "Hello from Docker!")]
        access.guide(self.ui)
        refresh.assert_called_once_with(self.ui, "jenkins", 998)
        self.assertIn("jenkins", run.call_args.args)
        self.ui.remember.assert_called_with("pending", "")
