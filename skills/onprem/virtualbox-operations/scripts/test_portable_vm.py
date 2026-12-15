from pathlib import Path
import tempfile
import unittest
import uuid
import zipfile
from unittest.mock import patch

import portable_vm as vm


class Portable(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.uid = str(uuid.uuid4())
        self.folder = self.root / "guest"
        self.folder.mkdir()
        self.cfg = self.folder / "guest.vbox"
        self.cfg.write_text(f'<VirtualBox><Machine uuid="{{{self.uid}}}"><MediaRegistry><HardDisks>'
                            '<HardDisk uuid="disk" type="Normal" location="disk.vdi"/>'
                            '</HardDisks></MediaRegistry><Hardware><AttachedDevice type="HardDisk">'
                            '<Image uuid="disk"/></AttachedDevice></Hardware></Machine></VirtualBox>')
        self.disk = self.folder / "disk.vdi"
        self.disk.write_bytes(b"fixture")
        self.archive = self.root / "vm.zip"
        with zipfile.ZipFile(self.archive, "x") as z:
            for path in self.folder.iterdir():
                z.write(path, path.name)
        (self.root / "SHA256SUMS").write_text(vm.hashed(self.archive) + "  vm.zip\n")

    def test_changed(self):
        vm.compare(self.archive, self.folder, self.uid)
        self.disk.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            vm.compare(self.archive, self.folder, self.uid)

    def test_unmanaged(self):
        with patch("portable_vm.ROOT", self.root), self.assertRaises(ValueError):
            vm.managed(self.folder, self.uid)

    def test_external(self):
        self.cfg.write_text(self.cfg.read_text().replace('location="disk', 'location="../disk'))
        with self.assertRaises(ValueError):
            vm.payload(self.folder, self.uid)

    def test_restore(self):
        with patch("portable_vm.archive_path", return_value=self.archive), \
                patch("portable_vm.Path.home", return_value=self.root), \
                patch("portable_vm.confirm", return_value=True), \
                patch("portable_vm.shutil.disk_usage") as disk:
            disk.return_value.free = 100*vm.GIB
            vm.rehearse()
            result, = (self.root / "Agentic-Rehearsals").iterdir()
            self.assertEqual((result / "disk.vdi").read_bytes(), self.disk.read_bytes())

    def test_reject_zip_traversal(self):
        with zipfile.ZipFile(self.archive, "a") as z:
            z.writestr("../escape", b"")
        (self.root / "SHA256SUMS").write_text(vm.hashed(self.archive) + "  vm.zip\n")
        with patch("portable_vm.archive_path", return_value=self.archive), self.assertRaises(ValueError):
            vm.rehearse()

    def test_arch(self):
        output = "ID: Debian_64\nDescription: Debian (64-bit)\nID: Debian_arm64\nDescription: Debian ARM"
        self.assertEqual(vm.profiles(output, True)[0][0], "Debian_arm64")
        self.assertEqual(vm.profiles(output, False)[0][0], "Debian_64")

    @patch("portable_vm.run")
    def test_no_force_or_replay(self, run):
        with patch("portable_vm.info", return_value={"VMState": "running"}), \
                patch("portable_vm.confirm", return_value=False), self.assertRaises(ValueError):
            vm.power(self.uid, False)
        run.assert_not_called()
        with patch("portable_vm.info", side_effect=[{"VMState": s} for s in ("running","running","poweroff")]), \
                patch("portable_vm.confirm", return_value=True):
            vm.power(self.uid, False)
        run.assert_called_once_with("controlvm", self.uid, "acpipowerbutton")

    @patch("portable_vm.profile", return_value=("Debian_64", "Debian", None))
    @patch("portable_vm.machines", return_value={})
    @patch("portable_vm.platform.machine", return_value="x86_64")
    def test_create_iso(self, arch, machines, profile):
        fake = self.root / "auto.iso"
        fake.write_bytes(b"test")
        folder = self.root / "newvm"
        def tool(*args, **kwargs):
            if args[0] == "--version":
                return "7.2.0r123"
            if args[0] == "createvm":
                folder.mkdir()
            return "ok"
        with patch("portable_vm.ROOT", self.root), patch("portable_vm.run", side_effect=tool) as run, \
                patch("portable_vm.info", return_value={"CfgFile": str(folder / "newvm.vbox")}), \
                patch("portable_vm.choose", return_value=1), patch("os.cpu_count", return_value=4), \
                patch("builtins.input", side_effect=["newvm", str(fake), "", "", "", "", "", "CREATE newvm", ""]):
            vm.create()
        calls = [call.args[0] for call in run.call_args_list]
        self.assertIn("createvm", calls)
        self.assertIn("createmedium", calls)
        self.assertNotIn("startvm", calls)
        self.assertTrue((folder / ".agentic-vm").is_file())

    def test_retirement_guard(self):
        with patch("portable_vm.ROOT", self.root), patch("portable_vm.choose", return_value=1), \
                patch("portable_vm.pick", return_value=(self.uid, {"VMState": "poweroff", "CfgFile": str(self.cfg)})), \
                patch("portable_vm.run") as run, self.assertRaises(ValueError):
            vm.retire()
        run.assert_not_called()
        self.assertTrue(self.cfg.is_file())

    def test_quarantine_restore(self):
        (self.folder / ".agentic-vm").write_text(self.uid)
        retained = self.root / (".retired-" + self.uid)
        self.folder.rename(retained)
        with patch("portable_vm.ROOT", self.root), patch("portable_vm.choose", side_effect=[3, 0]), \
                patch("portable_vm.machines", side_effect=[{}, {self.uid:"guest"}]), \
                patch("portable_vm.run") as run, patch("portable_vm.confirm", return_value=True):
            vm.retire()
        run.assert_called_once_with("registervm", self.cfg)
        self.assertTrue(self.disk.exists())

    def test_purge_requires_backup_and_matching_uuid(self):
        (self.folder / ".agentic-vm").write_text(self.uid)
        retained = self.root / (".retired-" + self.uid)
        self.folder.rename(retained)
        with patch("portable_vm.ROOT", self.root), patch("portable_vm.choose", side_effect=[2, 0]), \
                patch("portable_vm.machines", return_value={}), patch("portable_vm.archive_path", return_value=self.archive), \
                patch("portable_vm.confirm") as confirm, self.assertRaises(ValueError):
            vm.retire()
        confirm.assert_not_called()
        self.assertTrue((retained / "disk.vdi").exists())

    def test_reject_incompatible_media(self):
        fake = self.root / "guest.iso"
        fake.write_bytes(b"bad")
        with patch("portable_vm.profile", return_value=("Debian_64", "Debian", None)), patch("portable_vm.machines", return_value={}), \
                patch("portable_vm.run", return_value="7.2.2") as run, patch("portable_vm.choose", return_value=1), \
                patch("builtins.input", side_effect=["test", str(fake), "0"*64, "B"]), self.assertRaises(vm.nav.Jump):
            vm.create()
        run.assert_called_once_with("--version")
