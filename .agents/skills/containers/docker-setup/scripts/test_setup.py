import unittest
from unittest.mock import Mock, patch
import cli
import preflight as pf


class Setup(unittest.TestCase):
    @patch("platform.system", return_value="Windows")
    @patch("cli.shutil.which", return_value="winget")
    @patch("cli.run", return_value=(0, ""))
    def test_windows_cli(self, run, which, system):
        plan = cli.plan("I", None)
        self.assertIn("Docker.DockerCLI", plan)
        self.assertEqual(plan[-2:], ["--scope", "machine"])
        self.assertIsNone(cli.plan("S", "docker"))
        self.assertIsNone(cli.plan("I", "docker"))

    def test_missing(self):
        self.assertFalse(pf.verify(None))
        self.assertFalse(pf.verify("outside"))

    @patch.dict("os.environ", {}, clear=True)
    @patch("platform.system", return_value="Linux")
    @patch("preflight.run")
    def test_probe(self, run, system):
        for response, expected in [((0, "27.1"), True), ((1, "permission denied"), False),
                                   ((-1, ""), False), ((1, "too old"), False)]:
            run.side_effect = [(0, "Docker version 27"), (0, "default"), response]
            self.assertEqual(pf.verify("docker"), expected)

    def test_unsupported(self):
        with patch("platform.system", return_value="Other"), patch("cli.distro", return_value="other"):
            self.assertIsNone(cli.plan("I", None))

    @patch("platform.system", return_value="Linux")
    @patch.dict("os.environ", {}, clear=True)
    @patch("cli.distro", return_value="debian")
    @patch("cli.service", return_value="inactive")
    @patch("cli.Path")
    def test_plans(self, path, service, distro, system):
        path.return_value.exists.return_value = False
        self.assertEqual(cli.plan("S", "docker")[1], "start")
        self.assertIsNone(cli.plan("I", "docker"))
        service.return_value = "missing"
        with patch("cli.shutil.which", return_value=None), patch("cli.run") as run:
            run.side_effect = [(0, "Candidate: 27"), (0, "0 upgraded, 2 newly installed")]
            self.assertIn("docker-cli", cli.plan("I", None))
            run.side_effect = [(1, ""), (1, "")]
            self.assertIsNone(cli.plan("I", None))

    @patch("cli.plan", return_value=["systemctl", "start", "docker.service"])
    @patch("cli.os.geteuid", create=True, return_value=1000)
    @patch("cli.sys.stdin.isatty", return_value=True)
    @patch("cli.discover", return_value="docker")
    @patch("cli.verify", return_value=False)
    @patch("cli.run", return_value=(1, ""))
    def test_cancel_partial_interrupt(self, run, verify, discover, tty, uid, plan):
        ui = Mock()
        ui.ask.return_value = ""
        cli.change(ui, "S", "docker")
        run.assert_not_called()
        ui.ask.return_value = "APPLY"
        cli.change(ui, "S", "docker")
        ui.remember.assert_called_once_with("pending", "S")
        run.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            cli.change(ui, "S", "docker")
        ui.remember.assert_called_with("pending", "S")
