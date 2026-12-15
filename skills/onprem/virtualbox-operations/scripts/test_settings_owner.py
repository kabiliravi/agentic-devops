"""Disposable settings files only. No live VirtualBox or service calls."""
from contextlib import ExitStack
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
import uuid

import settings_owner as repair


class SettingsOwner(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.folder = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.uid = str(uuid.uuid4())
        self.cfg = self.folder / "test.vbox"
        self.cfg.write_text(f'<VirtualBox><Machine uuid="{{{self.uid}}}" name="demo"><Hardware/></Machine></VirtualBox>')
        self.cfg.chmod(0o600)
        self.disk = self.folder / "test.vdi"
        self.disk.write_bytes(b"unchanged")
        self.account = SimpleNamespace(pw_uid=65534, pw_gid=65534, pw_name="demo")

    def mock(self, obj, name, **kw):
        return self.stack.enter_context(patch.object(obj, name, **kw))

    def test_holder_errors_block(self):
        for code, out, err in [(0, "123", ""), (1, "", "denied"), (2, "", "")]:
            with patch.object(repair.subprocess, "run", return_value=SimpleNamespace(
                    returncode=code, stdout=out, stderr=err)), self.assertRaises(ValueError):
                repair.holders(self.disk)

    def test_linked_registry_blocked(self):
        folder = self.folder / ".config/VirtualBox"
        folder.mkdir(parents=True)
        (folder/"link.vbox").symlink_to(self.cfg)
        (folder/"VirtualBox.xml").write_text(
            f'<Root><MachineEntry uuid="{self.uid}" src="link.vbox"/></Root>')
        with self.assertRaisesRegex(ValueError, "direct settings"):
            repair.host.registry(SimpleNamespace(pw_dir=self.folder), direct_uuid=self.uid)

    def test_swap_and_hardlink_rejected(self):
        with self.cfg.open() as stream:
            snapshot = self.cfg.stat()
            os.link(self.cfg, self.disk.with_suffix(".link"))
            with self.assertRaises(ValueError):
                repair.pinned(stream.fileno(), self.cfg, snapshot)
            self.disk.replace(self.cfg)
            with self.assertRaises(ValueError):
                repair.pinned(stream.fileno(), self.cfg, snapshot)

    def fixture(self):
        self.mock(repair.ctl, "root_owner")
        self.mock(repair.host, "registry", return_value={self.uid: self.cfg})
        self.mock(repair.sessions, "inventory", return_value="poweroff")
        self.mock(repair.ctl, "command", return_value="")
        self.mock(repair.sessions, "service", return_value={"LoadState": "not-found"})
        self.mock(repair.host, "service_check", return_value=None)
        self.mock(repair.sessions, "processes", return_value=[])
        self.mock(repair.vm_power, "disk_paths", return_value=[self.disk])
        self.mock(repair, "holders")
        self.mock(repair, "readable", side_effect=[False, False, True])
        self.mock(repair, "ask", return_value="REPAIR " + self.uid)
        self.mock(repair.vm_power, "offline")
        # Simulate two UIDs even in a single-UID container. Use real file descriptors.
        original_stat, original_fstat = Path.stat, os.fstat
        def owned(info, owner):
            return SimpleNamespace(st_mode=info.st_mode, st_ino=info.st_ino, st_dev=info.st_dev,
                                   st_nlink=info.st_nlink, st_uid=owner, st_gid=owner,
                                   st_ctime_ns=info.st_ctime_ns)
        def stat(path, **kwargs):
            info = original_stat(path, **kwargs)
            return owned(info, 65534) if path in (self.folder, self.disk) else info
        self.stack.enter_context(patch.object(Path, "stat", stat))
        self.change = self.mock(os, "fchown")
        self.mock(os, "fstat", side_effect=lambda fd: owned(original_fstat(fd), 65534 if self.change.called else 0))

    @unittest.skipUnless(Path("/proc/self/fd").is_dir(), "Linux descriptor check")
    def test_both_holder_checks_see_no_repair_descriptor(self):
        self.fixture()
        checks = []
        def inspect(path):
            if path == self.cfg:
                checks.append(path)
                for entry in Path("/proc/self/fd").iterdir():
                    try:
                        self.assertNotEqual(os.readlink(entry), str(path))
                    except FileNotFoundError:
                        continue
        repair.holders.side_effect = inspect
        self.assertTrue(repair.recover(self.uid, self.cfg, self.account))
        self.assertEqual(checks, [self.cfg, self.cfg])

    def test_replaced_config_after_approval_is_blocked(self):
        self.fixture()
        def replace(prompt):
            temp = self.folder / "replacement"
            temp.write_bytes(self.cfg.read_bytes())
            temp.chmod(0o600)
            temp.replace(self.cfg)
            return "REPAIR " + self.uid
        repair.ask.side_effect = replace
        with self.assertRaisesRegex(ValueError, "unchanged"):
            repair.recover(self.uid, self.cfg, self.account)
        self.change.assert_not_called()

    def test_repair_one_file(self):
        self.fixture()
        data = self.cfg.read_bytes()
        disk = self.disk.stat()
        self.assertTrue(repair.recover(self.uid, self.cfg, self.account))
        info = self.cfg.stat()
        self.change.assert_called_once()
        self.assertEqual(self.change.call_args.args[1:], (65534, 65534))
        self.assertEqual(info.st_mode & 0o7777, 0o600)
        self.assertEqual(self.cfg.read_bytes(), data)
        self.assertEqual(self.disk.stat(), disk)
        repair.vm_power.offline.assert_called_once_with(self.uid, self.cfg, self.account)

    def test_unreadable_after_change_blocks_completion(self):
        self.fixture()
        repair.readable.side_effect = [False, False, False]
        with self.assertRaisesRegex(ValueError, "access unverified"):
            repair.recover(self.uid, self.cfg, self.account)
        self.change.assert_called_once()
        repair.vm_power.offline.assert_not_called()

    def test_conflicting_root_inventory(self):
        self.fixture()
        repair.sessions.inventory.return_value = "running"
        with self.assertRaisesRegex(ValueError, "confirm poweroff"):
            repair.recover(self.uid, self.cfg, self.account)
        repair.ask.assert_not_called()
        self.change.assert_not_called()

    def test_cancel(self):
        self.fixture()
        repair.ask.return_value = ""
        self.assertFalse(repair.recover(self.uid, self.cfg, self.account))
        self.change.assert_not_called()

    def test_guest_appears_during_confirmation(self):
        self.fixture()
        repair.sessions.processes.side_effect = [[], [(0, "42")]]
        with self.assertRaisesRegex(ValueError, "process still present"):
            repair.recover(self.uid, self.cfg, self.account)
        self.change.assert_not_called()
