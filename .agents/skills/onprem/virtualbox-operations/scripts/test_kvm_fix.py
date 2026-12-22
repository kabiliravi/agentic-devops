import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import kvm_fix as k


class KvmFix(unittest.TestCase):
    def setUp(self):
        locks = patch.object(k, "package_check")
        self.locks = locks.start()
        self.addCleanup(locks.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        replacements = patch.multiple(k, IMAGE=root / "image", CONF=root / "option",
                                      FLAG=root / "flag", BACKUPS=root)
        replacements.start()
        self.addCleanup(replacements.stop)
        k.IMAGE.write_text("original")
        self.fail = False
        self.override = ""
        self.embedded = False
        mock = patch.object(k, "run", side_effect=self.command)
        mock.start()
        self.addCleanup(mock.stop)

    def command(self, cmd, *args):
        if cmd.endswith("/modinfo"):
            return "enable_virt_at_load: (bool)"
        if cmd.endswith("/modprobe"):
            return self.override + (k.CONF.read_text() if k.CONF.exists() else "")
        if cmd.endswith("/lsinitramfs"):
            return "lib/kvm.ko.xz\n" + (str(k.CONF).lstrip("/") if self.embedded else "")
        self.assertEqual(cmd, "/usr/sbin/update-initramfs")
        self.assertEqual(args, ("-u", "-k", k.RELEASE))
        if self.fail:
            raise OSError("failed rebuild")
        self.embedded = k.CONF.exists()
        k.IMAGE.write_text("rebuilt")

    def change(self, apply):
        prompt = ("APPLY " if apply else "ROLLBACK ") + k.HOST
        with patch("builtins.input", side_effect=["READY", prompt] if apply else [prompt]):
            k.change(apply)

    def test_round_trip_and_backup(self):
        self.change(True)
        self.assertEqual(k.CONF.read_text(), k.BODY)
        self.assertEqual(next(k.BACKUPS.glob("*/image")).read_text(), "original")
        self.change(True)
        self.assertEqual(len(list(k.BACKUPS.glob("*/image"))), 1)
        self.change(False)
        self.assertFalse(k.CONF.exists())
        self.assertFalse(self.embedded)

    def test_cancel(self):
        with patch("builtins.input", return_value=""), self.assertRaises(ValueError):
            k.change(True)
        self.assertFalse(k.CONF.exists())

    def test_foreign_configuration(self):
        k.CONF.write_text("local")
        with self.assertRaises(ValueError):
            self.change(True)
        self.assertEqual(k.CONF.read_text(), "local")

    def test_conflict(self):
        self.override = "options kvm enable_virt_at_load=1\n"
        with self.assertRaises(ValueError):
            self.change(True)
        self.assertFalse(k.CONF.exists())

    def test_rebuild_failure(self):
        self.fail = True
        with self.assertRaises(OSError):
            self.change(True)
        self.assertFalse(k.CONF.exists())
        self.fail = False
        self.change(True)
        self.fail = True
        with self.assertRaises(OSError):
            self.change(False)
        self.assertEqual(k.CONF.read_text(), k.BODY)

    def test_busy_host(self):
        self.locks.side_effect = ValueError("busy")
        with self.assertRaisesRegex(ValueError, "busy"):
            self.change(True)
        self.assertFalse(k.CONF.exists())

    def test_missing_recovery_confirmation(self):
        with patch("builtins.input", return_value="APPLY " + k.HOST), self.assertRaises(ValueError):
            k.change(True)
        self.locks.assert_not_called()
