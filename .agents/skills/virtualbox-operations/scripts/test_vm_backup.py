import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import vm_backup as b


class Backup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        source = self.root / "machine"
        source.mkdir(mode=0o700)
        self.dest = self.root / "disk"
        self.dest.mkdir()
        self.cfg = source / "guest.vbox"
        self.cfg.write_text('<VirtualBox><Machine uuid="{id}"><MediaRegistry><HardDisks>'
                            '<HardDisk uuid="disk" format="VDI" location="guest.vdi"/>'
                            '</HardDisks></MediaRegistry><Hardware><AttachedDevice type="HardDisk">'
                            '<Image uuid="disk"/></AttachedDevice></Hardware></Machine></VirtualBox>')
        self.vdi = source / "guest.vdi"
        with self.vdi.open("wb") as f:
            f.seek(4 * 1024 * 1024)
            f.write(b"sample")
        self.account = SimpleNamespace(pw_uid=os.geteuid())
        self.data = {"disk": str(self.vdi)}
        cmd = patch.object(b.ctl, "owner_command", side_effect=lambda acct, *args: args)
        cmd.start()
        self.addCleanup(cmd.stop)

    def test_archive_restore_and_corruption(self):
        fd = os.open(self.dest, os.O_DIRECTORY)
        self.addCleanup(os.close, fd)
        folder = b.archive(Path("/proc/self/fd") / str(fd), self.cfg, "id", self.account, lambda: None)
        b.verify(folder)
        restore = self.root / "restore"
        restore.mkdir()
        subprocess.run(["tar", "-xf", str((folder / "vm.tar").resolve()), "-C", str(restore)], check=True)
        for item in (self.cfg, self.vdi):
            self.assertEqual(b.digest(item), b.digest(restore / item.name))
        (folder / "vm.tar").write_bytes(b"damaged")
        with self.assertRaises(ValueError):
            b.verify(folder)

    def test_interrupted(self):
        with patch.object(b.subprocess, "run", side_effect=OSError("full")), self.assertRaises(OSError):
            b.archive(self.dest, self.cfg, "id", self.account, lambda: None)
        partial, = self.dest.glob("VirtualBox-Backups/id/*")
        self.assertTrue(partial.name.endswith(".partial"))
        with self.assertRaises(ValueError):
            b.verify(partial)

    def test_unsafe_parent(self):
        (self.dest / "VirtualBox-Backups").symlink_to(self.root)
        with self.assertRaises(ValueError):
            b.private(self.dest / "VirtualBox-Backups")

    def test_layout(self):
        self.assertGreater(b.layout(self.cfg, "id", self.data, self.account), b.GIB)
        (self.cfg.parent / "link").symlink_to(self.vdi)
        with self.assertRaises(ValueError):
            b.layout(self.cfg, "id", self.data, self.account)

    def test_snapshot(self):
        self.cfg.write_text(self.cfg.read_text().replace("<Hardware>", "<Snapshot/><Hardware>"))
        with self.assertRaisesRegex(ValueError, "Snapshot"):
            b.layout(self.cfg, "id", self.data, self.account)

    def test_disks(self):
        rows = []
        for num, point in enumerate(("/", "/vm", "/other", "/dest", None)):
            disk = ("a", "b", "b", "c", "d")[num]
            if num != 2:
                rows.append({"name": disk, "type": "disk", "maj:min": disk,
                             "mountpoints": [], "fstype": None})
            rows.append({"name": disk+str(num), "type": "part", "maj:min": str(num),
                         "mountpoints": [point] if point else [], "size": 9*b.GIB,
                         "pkname": disk, "fstype": "ext4"})
        dev = lambda path: {"/": "0", "/vm": "1", "/other": "2", "/dest": "3"}[str(path)]
        with patch.object(b.ctl, "command", return_value=json.dumps({"blockdevices": rows})), \
                patch.object(b, "device", side_effect=dev), patch.object(Path, "is_mount", return_value=True), \
                patch.object(Path, "stat", return_value=SimpleNamespace(st_uid=0, st_mode=0o755)), \
                patch.object(b.shutil, "disk_usage", return_value=SimpleNamespace(free=5*b.GIB)), \
                patch.object(b.os, "statvfs", return_value=SimpleNamespace(f_flag=0)) as flags:
            self.assertEqual(b.inventory(Path("/vm")), [(Path("/dest"), "3", "c3")])
            self.assertFalse(b.inventory(Path("/vm"), 6*b.GIB))
            flags.return_value.f_flag = os.ST_RDONLY
            self.assertFalse(b.inventory(Path("/vm")))

    def test_stopped_only_after_selection_and_consent(self):
        from contextlib import ExitStack
        account = SimpleNamespace(pw_name="test", pw_uid=os.geteuid())
        current = dict(self.data, VMState="running")
        choice = (self.dest, b.device(self.dest), "test")
        with ExitStack() as stack:
            def mock(name, **kwargs):
                return stack.enter_context(patch("vm_backup." + name, **kwargs))
            mock("ctl.root_owner")
            stack.enter_context(patch.object(b.ctl, "owner", None))
            mock("socket.gethostname", return_value="host")
            mock("pwd.getpwnam", return_value=account)
            mock("admin.registry", return_value={"id": self.cfg})
            mock("admin.check_config", return_value=current)
            mock("admin.service_check")
            mock("admin.disk_check")
            mock("package_check")
            choices = mock("inventory", return_value=[choice])
            transition = mock("admin.transition")
            prompt = stack.enter_context(patch("builtins.input"))
            prompt.side_effect = ["host", "test", "1"]
            b.backup(False)
            transition.assert_not_called()
            prompt.side_effect = ["host", "test", "1", "1", ""]
            with self.assertRaisesRegex(ValueError, "Cancelled"):
                b.backup(True)
            transition.assert_not_called()
            choices.return_value = []
            prompt.side_effect = ["host", "test", "1"]
            with self.assertRaisesRegex(ValueError, "No eligible"):
                b.backup(True)
            transition.assert_not_called()
