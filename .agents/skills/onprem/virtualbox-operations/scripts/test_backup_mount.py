import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import backup_mount as m
import vm_backup as b


class GuidedMount(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.cfg = Path("/guest/file.vbox")
        self.device = ("key", "8:33", "test1", (str(m.TARGET),))

    def mock(self, key, **kwargs):
        return self.stack.enter_context(patch("backup_mount." + key, **kwargs))

    def setup_disk(self, mounted=True):
        self.mock("Path.read_text", return_value="")
        self.mock("candidates", return_value=[self.device if mounted else self.device[:3] + ((),)])
        self.mock("identity", return_value=Path("/dev/test1"))
        self.mode = self.mock("mode", return_value="ro")
        self.inspect = self.mock("inspect")
        self.attach = self.mock("attach")
        self.clean = self.mock("clean")
        self.command = self.mock("ctl.command")

    def guide(self, *inputs):
        with patch("builtins.input", side_effect=inputs):
            return m.guide(self.cfg, lambda choices: 0)

    def test_existing_readonly_mount(self):
        self.setup_disk()
        self.assertIsNone(self.guide("", ""))
        self.inspect.assert_called_once_with(self.cfg)
        self.command.assert_not_called()
        self.attach.assert_not_called()

    def test_inspection_from_unmounted(self):
        self.setup_disk(False)
        self.guide("INSPECT test1", "", "")
        self.attach.assert_called_once_with(Path("/dev/test1"), "8:33", False)
        self.command.assert_not_called()

    def test_cancel_inspection(self):
        self.setup_disk(False)
        with self.assertRaises(ValueError):
            self.guide("")
        self.attach.assert_not_called()

    def test_reopen_writable(self):
        self.setup_disk()
        self.mode.side_effect = ["ro", "ro", "rw"]
        self.assertEqual(self.guide("", "WRITE test1"), (m.TARGET, "8:33", "test1"))
        self.command.assert_called_once_with("/usr/bin/umount", str(m.TARGET), timeout=120)
        self.attach.assert_called_once_with(Path("/dev/test1"), "8:33", True)

    def test_busy_mount(self):
        self.setup_disk()
        self.command.side_effect = ValueError("busy")
        with self.assertRaisesRegex(ValueError, "busy"):
            self.guide("", "WRITE test1")
        self.attach.assert_not_called()

    def test_unclean(self):
        self.setup_disk()
        self.clean.side_effect = ValueError("dirty")
        with self.assertRaisesRegex(ValueError, "dirty"):
            self.guide("", "WRITE test1")
        self.attach.assert_not_called()

    def test_detach(self):
        self.setup_disk()
        self.assertIsNone(self.guide("DETACH"))
        self.command.assert_called_once()
        self.attach.assert_not_called()

    def test_mount_options(self):
        self.mock("dev", return_value="8:33")
        row = {"target": str(m.TARGET), "maj:min": "8:33", "fsroot": "/", "fstype": "ext4"}
        cmd = self.mock("ctl.command")
        for options in ("ro,norecovery", "ro,noload", "rw", "rw,norecovery", "ro"):
            row["options"] = "nodev,nosuid,noexec," + options
            cmd.return_value = json.dumps({"filesystems": [row]})
            if options in ("rw,norecovery", "ro"):
                with self.assertRaises(ValueError):
                    m.mode("8:33")
            else:
                self.assertEqual(m.mode("8:33"), options[:2])

    def test_owner_private_volume(self):
        self.assertTrue(b.safe_root(SimpleNamespace(st_uid=10, st_mode=0o700), 10))
        self.assertFalse(b.safe_root(SimpleNamespace(st_uid=10, st_mode=0o755), 10))
        self.assertFalse(b.safe_root(SimpleNamespace(st_uid=10, st_mode=0o700), 11))

    def test_vault_swapped(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaisesRegex(ValueError, "moved"):
                with b.vault(root) as pinned:
                    (root / "VirtualBox-Backups").rename(root / "original")
                    (root / "VirtualBox-Backups").mkdir()
                    (pinned / "safe").touch()
            self.assertTrue((root / "original/safe").is_file())
