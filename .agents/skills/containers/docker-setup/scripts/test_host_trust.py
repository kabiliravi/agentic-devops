# SPDX-License-Identifier: GPL-3.0-only
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
import host_trust as ht


class HostTrust(unittest.TestCase):
    def test_no_remote_daemon(self):
        with patch.dict(ht.os.environ,{"DOCKER_HOST":"tcp://remote.invalid"}), patch.object(ht,"command") as run:
            with self.assertRaises(ValueError):
                ht.daemon([])
            run.assert_not_called()

    def test_identity_check(self):
        fp = "SHA256:"+"a"*43
        with patch.object(ht,"command",side_effect=[(0,b"example.invalid ssh-ed25519 abc\n"),(0,("256 "+fp).encode())]):
            ht.trusted(b"entry","example.invalid",fp)
        with patch.object(ht,"command",side_effect=[(0,b"example.invalid ssh-ed25519 abc\n"),(0,b"256 wrong")]):
            with self.assertRaises(ValueError):
                ht.trusted(b"entry","example.invalid",fp)
        with self.assertRaises(ValueError):
            ht.trusted(b"-----BEGIN PRIVATE KEY-----","example.invalid",fp)

    def test_existing_link_or_empty_file_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"trust"
            self.assertFalse(ht.inspect(p))
            p.touch()
            with self.assertRaises(ValueError):
                ht.inspect(p)

    def test_existing_trust_never_installed_and_smoke_is_isolated(self):
        u=Mock()
        u.ask.side_effect=["jenkins","node","server","fp","demo:1","101:104","SMOKE"]
        with patch.object(ht.os,"geteuid",return_value=0,create=True), \
             patch.object(ht,"as_user",return_value=([],Path("."))), \
             patch.object(ht,"daemon",return_value=["docker"]),patch.object(ht.platform,"node",return_value="node"), \
             patch.object(ht,"trusted"),patch.object(ht,"inspect",return_value=True), \
             patch.object(ht,"DEST") as dest,patch.object(ht,"command",side_effect=[(0,b""),(0,b"sha256:"+b"a"*64),(0,b"")]) as run:
            dest.parent.resolve.return_value=dest.parent
            dest.parent.stat.return_value.st_uid=0
            dest.parent.stat.return_value.st_mode=0o755
            ht.guide(u)
            args=run.call_args.args[0]
            for item in ("--network=none","--pull=never","--read-only","--rm","101:104"):
                self.assertIn(item,args)
            self.assertNotIn(ht.INSTALL,str(run.call_args_list))

    def test_creation_only_on_exact_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder).resolve()/"approved"
            source.write_bytes(b"public fixture")
            for choice in ("", "INSTALL other", "INSTALL node"):
                ui=Mock()
                ui.ask.side_effect=["jenkins","node","server","fingerprint",str(source),choice,""]
                with patch.object(ht.os,"geteuid",return_value=0,create=True), \
                     patch.object(ht,"as_user",return_value=([],Path("."))), \
                     patch.object(ht,"daemon",return_value=["docker"]),patch.object(ht.platform,"node",return_value="node"), \
                     patch.object(ht,"trusted"),patch.object(ht,"inspect",side_effect=[False,True]), \
                     patch.object(ht,"DEST") as dest,patch.object(ht,"command",return_value=(0,b"")) as run:
                    dest.parent.resolve.return_value=dest.parent
                    dest.parent.stat.return_value.st_uid=0
                    dest.parent.stat.return_value.st_mode=0o755
                    dest.read_bytes.return_value=source.read_bytes()
                    ht.guide(ui)
                    if choice=="INSTALL node":
                        self.assertEqual(run.call_args_list[0].args, (["/bin/sh","-c",ht.INSTALL],source.read_bytes()))
                    else:
                        run.assert_not_called()
