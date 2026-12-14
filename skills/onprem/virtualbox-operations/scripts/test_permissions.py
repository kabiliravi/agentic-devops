import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

import permissions as perm


class Permissions(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.vm=self.folder/"vm"
        self.vm.mkdir()
        self.cfg=self.vm/"test.vbox"
        self.disk=self.vm/"disk.vdi"
        self.uid=str(uuid.uuid4())
        self.account=SimpleNamespace(pw_uid=os.getuid(),pw_dir=str(self.folder))
        self.data={"VMState":"running","SATA-0-0":str(self.disk)}
        self.cfg.write_text(f"""<VirtualBox xmlns="urn:test"><Machine uuid="{{{self.uid}}}">
        <MediaRegistry><HardDisks><HardDisk uuid="test" format="VDI" type="Normal" location="disk.vdi"/></HardDisks></MediaRegistry>
        <Hardware><StorageControllers><StorageController><AttachedDevice type="HardDisk"><Image uuid="test"/></AttachedDevice>
        </StorageController></StorageControllers></Hardware></Machine></VirtualBox>""")
        self.disk.write_bytes(b"sample")
        self.vm.chmod(0o1777)
        self.disk.chmod(0o1777)

    def execute(self,choice):
        with patch("builtins.input",return_value=choice):
            perm.permissions(self.uid,self.cfg,self.account,self.folder,self.data,choice=="RESTORE")

    def modes(self):
        return tuple(stat.S_IMODE(p.stat().st_mode) for p in (self.vm,self.disk))

    def test_private_and_undo(self):
        self.execute("")
        self.assertEqual(self.modes(),(0o1777,0o1777))
        self.execute("PRIVATE")
        self.assertEqual(self.modes(),(0o700,0o600))
        self.execute("RESTORE")
        self.assertEqual(self.modes(),(0o1777,0o1777))
        self.assertEqual(self.disk.read_bytes(),b"sample")

    def test_disk_only(self):
        self.execute("DISK")
        self.assertEqual(self.modes(),(0o1777,0o600))
        self.disk.chmod(0o640)
        with self.assertRaises(ValueError):self.execute("RESTORE")

    def test_symlink_and_hardlink(self):
        self.disk.unlink()
        self.disk.symlink_to(self.cfg)
        with self.assertRaises(OSError):self.execute("PRIVATE")
        self.disk.unlink()
        os.link(self.cfg,self.disk)
        with self.assertRaises(ValueError):self.execute("PRIVATE")

    def test_mismatch(self):
        self.account.pw_uid+=1
        with self.assertRaises(ValueError):self.execute("PRIVATE")

    def test_shared_directory(self):
        (self.vm/"other.vbox").touch()
        with self.assertRaises(ValueError):self.execute("PRIVATE")
        self.assertEqual(self.modes(),(0o1777,0o1777))

    def test_partial_failure(self):
        original=os.fchmod
        def fail_second(fd,mode):
            if mode==0o700:raise OSError("simulated")
            original(fd,mode)
        with patch.object(os,"fchmod",side_effect=fail_second),self.assertRaises(OSError):
            self.execute("PRIVATE")
        self.assertEqual(self.modes(),(0o1777,0o1777))
