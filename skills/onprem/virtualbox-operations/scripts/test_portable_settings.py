import unittest
from unittest.mock import patch

import portable_settings as editor
import workflow


class PortableSettings(unittest.TestCase):
    def setUp(self):
        self.data = dict(VMState="poweroff", CfgFile="Debian VM.vbox", cpus="1",
                         memory="2048", nic1="nat", cableconnected1="on")
        for name, result in [("choose", 0), ("ask", "2"), ("confirm", True),
                             ("os.cpu_count", 4), ("vm.info", self.data), ("vm.run", "")]:
            mock = patch("portable_settings." + name, return_value=result)
            setattr(self, name.split(".")[-1], mock.start())
            self.addCleanup(mock.stop)

    def test_platform_routes(self):
        for system in ("Windows", "Darwin", "FreeBSD", "NetBSD", "Linux"):
            with patch("workflow.platform.system", return_value=system), patch(
                    "workflow.Path.exists", return_value=False):
                self.assertEqual(workflow.menu("host")[8], "configure")
                self.assertNotIn("kvm", workflow.menu("host"))
        for role in ("client", "guest"):
            self.assertNotIn("configure", workflow.menu(role))
        with patch("workflow.on_debian", return_value=True):
            if workflow.sys.version_info >= (3, 9):
                self.assertEqual(workflow.menu("host")[17], "power")

    def test_verified_changes(self):
        for i, (key, new) in enumerate([("cpus", "2"), ("memory", "4096"), ("cableconnected1", "off")]):
            self.choose.return_value = i
            self.ask.return_value = new
            self.info.side_effect = [self.data, dict(self.data, **{key: new})]
            editor.configure("uuid", self.data)
            self.run.assert_called_once_with("modifyvm", "uuid", "--" + key, new)
            self.run.reset_mock()

    def test_refusals(self):
        for state in ("running", "saved", "paused"):
            with self.assertRaises(ValueError):
                editor.configure("uuid", dict(self.data, VMState=state))
        self.ask.side_effect = ["0", "-1", "5", "2 --other", "1"]
        editor.configure("uuid", self.data)
        self.assertEqual(self.ask.call_count, 5)
        self.ask.side_effect = None
        self.ask.return_value = "2"
        self.confirm.return_value = False
        with self.assertRaises(ValueError):
            editor.configure("uuid", self.data)
        self.confirm.return_value = True
        self.info.return_value = dict(self.data, memory="4096")
        with self.assertRaises(ValueError):
            editor.configure("uuid", self.data)
        self.run.assert_not_called()

    def test_failed_readback(self):
        with self.assertRaisesRegex(ValueError, "Verification failed"):
            editor.configure("uuid", self.data)
        self.run.assert_called_once()
