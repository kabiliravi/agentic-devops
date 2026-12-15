import io
import os
import tarfile
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import vm_restore as r


class Restore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.disk = self.base / "source"
        for obj, name, val in ((r, "BASE", self.base), (r.mounts, "TARGET", self.disk)):
            mock = patch.object(obj, name, val)
            mock.start()
            self.addCleanup(mock.stop)
        self.host = str(uuid.uuid4())
        self.folder = self.disk / "VirtualBox-Backups" / self.host / "2026-01-01T000000.000000Z"
        for path in (self.disk, self.folder.parent.parent, self.folder.parent, self.folder):
            path.mkdir(mode=0o700)
        self.key = uuid.uuid4()
        self.xml = (f'<VirtualBox><Machine uuid="{{{self.host}}}"><MediaRegistry><HardDisks>'
                    f'<HardDisk uuid="{{{self.key}}}" format="VDI" location="disk.vdi"/>'
                    '</HardDisks></MediaRegistry><Hardware><AttachedDevice type="HardDisk">'
                    f'<Image uuid="{{{self.key}}}"/></AttachedDevice></Hardware></Machine></VirtualBox>').encode()
        header = bytearray(512)
        header[64:68] = bytes.fromhex("7f10dabe")
        header[68:72] = (65537).to_bytes(4, "little")
        header[76] = 1
        header[392:408] = self.key.bytes_le
        self.files = [("./guest.vbox", self.xml), ("./disk.vdi", bytes(header))]
        self.write(self.files)

    def write(self, items):
        path = self.folder / "vm.tar"
        with tarfile.open(path, "w") as tar:
            for name, data in items:
                info = tarfile.TarInfo(name)
                if data is None:
                    info.type = tarfile.SYMTYPE
                    info.linkname = "/"
                    tar.addfile(info)
                else:
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
        self.sha = r.digest(path)
        manifest = self.folder / "SHA256SUMS"
        manifest.write_text(self.sha + "  vm.tar\n")
        for file in (path, manifest):
            file.chmod(0o600)

    @patch("vm_restore.capacity")
    def test_rehearsal(self, capacity):
        (self.folder.parent / (self.folder.name + ".partial")).mkdir()
        self.assertEqual(r.catalog(), [self.folder])
        r.preview(self.folder)
        root = r.extract(self.folder, self.sha)
        self.assertEqual(r.validate(root, self.host), [root/"disk.vdi"])
        second = r.extract(self.folder, self.sha)
        self.assertNotEqual(root, second)
        with patch("builtins.input", return_value="PLAN"):
            r.prepare(root, self.host)
        self.assertTrue((root.parent / (root.name + ".recovery.txt")).exists())
        with self.assertRaises(ValueError):
            r.validate(root, str(uuid.uuid4()))
        (root/"disk.vdi").write_bytes(bytes(512))
        with self.assertRaises(ValueError):
            r.validate(root, self.host)

    def test_bad_archive(self):
        for item in (("../escape", b""), ("/abs", b""), ("link", None), ("disk.vdi", b"")):
            self.write(self.files + [item])
            with self.assertRaises(ValueError):
                r.preview(self.folder)

    def test_changed(self):
        (self.folder / "vm.tar").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            r.extract(self.folder, self.sha)
        self.assertFalse((self.base / "VirtualBox-Rehearsals").exists())

    def test_space(self):
        with self.assertRaises(ValueError):
            r.capacity(2**62)

    def test_order(self):
        session = r.Rehearsal()
        with self.assertRaises(ValueError):
            session.step(8)
        with self.assertRaises(ValueError):
            session.step(4)
        with patch.object(session, "mounted"):
            session.folder = self.folder
            with self.assertRaises(ValueError):
                session.step(7)

    def test_real_gnu_tar_roundtrip(self):
        import vm_backup
        from types import SimpleNamespace
        source = self.base / "machine"
        source.mkdir()
        config = source / "guest.vbox"
        config.write_bytes(self.xml)
        with (source / "disk.vdi").open("wb") as stream:
            stream.write(self.files[1][1])
            stream.seek(8 * 1024 * 1024)
            stream.write(b"last block")
        with patch.object(r.ctl, "owner_command", side_effect=lambda account, *args: args):
            mask = os.umask(0o077)
            try:
                backup = vm_backup.archive(self.disk, config, self.host, SimpleNamespace(), lambda: None)
            finally:
                os.umask(mask)
        session = r.Rehearsal()
        with patch.object(session, "mounted"), patch.object(r, "capacity"), \
                patch("builtins.input", side_effect=["1", "RESTORE " + backup.name, "PLAN"]):
            for step in (3, 4, 5, 6, 7, 8, 9):
                session.step(step)
        self.assertEqual(r.digest(source/"disk.vdi"), r.digest(session.restored/"disk.vdi"))

    def test_read_only_required(self):
        session = r.Rehearsal()
        session.disk = ("example", "8:1", "disk", ("mounted",))
        with patch.object(r.mounts, "identity"), patch.object(r.mounts, "mode", return_value="rw"):
            with self.assertRaisesRegex(ValueError, "Read-only"):
                session.step(3)
