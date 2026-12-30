# SPDX-License-Identifier: GPL-3.0-only
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock,Mock,patch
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

    def test_fetch_one_pinned_key(self):
        fp = "SHA256:"+"a"*43
        with patch.object(ht,"command",return_value=(0,b"ignored ssh-rsa aaa\nignored ssh-ed25519 bbb\n")) as run, \
             patch.object(ht,"trusted",side_effect=[ValueError(),None]):
            self.assertEqual(ht.fetch_verified("[demo.test]:2222",fp),b"[demo.test]:2222 ssh-ed25519 bbb\n")
            self.assertEqual(run.call_args.args[0][-3:],["-p","2222","demo.test"])
        with patch.object(ht,"command",return_value=(0,b"demo.test ssh-ed25519 abc\n")), \
             patch.object(ht,"trusted",side_effect=ValueError()):
            with self.assertRaisesRegex(ValueError,"No offered key"):
                ht.fetch_verified("demo.test",fp)
        with patch.object(ht,"command") as run:
            for invalid in ("-f", "a,b", "host/24", "[demo.test]:70000"):
                with self.assertRaises(ValueError):
                    ht.fetch_verified(invalid,fp)
            run.assert_not_called()

    def test_handoff_suggestions_only(self):
        with patch.dict(ht.os.environ, {"SKILL_BIND_HINTS":'{"host":"demo.test"}'}), \
             patch.object(ht.sys,"argv",["cli.py"]):
            self.assertEqual(ht.handoff(),{"host":"demo.test"})
            self.assertIsNone(ht.handoff())
            ht.os.environ["SKILL_BIND_HINTS"]='{"install":"yes"}'
            with self.assertRaises(ValueError):
                ht.handoff()

    def test_guided_source_menu(self):
        ui=Mock()
        ui.menu.side_effect=["H","B","F","P"]
        ui.ask.return_value="/approved"
        self.assertEqual(ht.choose_source(ui,"demo.test"),"")
        self.assertEqual(ht.choose_source(ui,"demo.test"),"FETCH")
        self.assertEqual(ht.choose_source(ui,"demo.test"),"/approved")

    def test_auto_fetch_install_and_smoke(self):
        data=b"demo.test ssh-ed25519 fixture"
        hints={"host":"demo.test","image":"team/ci:1","user":"101:104"}
        ui=Mock()
        ui.menu.return_value="F"
        ui.ask.side_effect=["jenkins","node","demo.test","fp","INSTALL node","team/ci:1","101:104","SMOKE"]
        with (patch.object(ht.os,"geteuid",return_value=0,create=True),
              patch.object(ht,"as_user",return_value=([],Path("."))),
              patch.object(ht,"daemon",return_value=["docker"]),
              patch.object(ht.platform,"node",return_value="node"),
              patch.object(ht,"trusted") as verify, patch.object(ht,"inspect",side_effect=[False,True]),
              patch.object(ht,"fetch_verified",return_value=data) as fetch,
              patch.object(ht,"DEST") as dest,
              patch.object(ht,"command",side_effect=[(0,b""),(0,b""),(0,b"sha256:"+b"a"*64),(0,b"")]) as run):
            dest.parent.resolve.return_value=dest.parent
            dest.parent.stat.return_value.st_uid=0
            dest.parent.stat.return_value.st_mode=0o755
            dest.read_bytes.return_value=data
            ht.guide(ui,hints)
            fetch.assert_called_once_with("demo.test","fp")
            verify.assert_called_once_with(data,"demo.test","fp")
            self.assertEqual(run.call_args_list[0].args, (["/bin/sh","-c",ht.INSTALL],data))
            self.assertIn("--network=none",run.call_args.args[0])
            ui.event.assert_called_with("mount_verified")
            self.assertEqual(ui.ask.call_args_list[2].kwargs["default"],"demo.test")

    def test_private_executor_home_is_never_probed_after_sudo(self):
        ui=Mock()
        ui.ask.side_effect=["jenkins","SUDO",""]
        private_home=MagicMock(spec=Path)
        private_home.__truediv__.side_effect=PermissionError("private Jenkins home")
        prefix=["sudo","-n","-H","-u","jenkins","--"]
        with (patch.object(ht.os,"geteuid",return_value=1000,create=True),
              patch.object(ht.subprocess,"run",return_value=Mock(returncode=0)) as sudo,
              patch.object(ht,"as_user",return_value=(prefix,private_home)),
              patch.object(ht,"daemon",return_value=["docker"]) as daemon,
              patch.object(ht,"inspect",return_value=False) as inspect,
              patch.object(ht,"DEST") as dest):
            dest.parent.resolve.return_value=dest.parent
            dest.parent.stat.return_value.st_uid=0
            dest.parent.stat.return_value.st_mode=0o755
            ht.guide(ui,{})
            sudo.assert_called_once_with(["/usr/bin/sudo","-v"],timeout=90)
            self.assertFalse(private_home.mock_calls)
            daemon.assert_called_once_with(prefix)
            inspect.assert_called_once_with(dest)

    def test_retry_only_on_explicit_request(self):
        ui=Mock()
        ui.ask.side_effect=["R",""]
        with patch.object(ht,"guide",side_effect=["stopped","stopped"]) as guide:
            ht.repair_session(ui,{})
        self.assertEqual(guide.call_count,2)
        self.assertEqual(ui.begin_run.call_count,2)

    def test_permission_error_names_stage_and_path(self):
        ui=Mock()
        ui.ask.return_value="jenkins"
        with (patch.object(ht.os,"geteuid",return_value=0,create=True),
              patch.object(ht,"as_user",return_value=([],None)),
              patch.object(ht,"daemon",side_effect=PermissionError(13,"Denied","/usr/bin/docker")),
              patch("builtins.print") as output):
            self.assertEqual(ht.guide(ui,{}),"stopped")
            self.assertIn("Docker endpoint check",str(output.call_args_list))
            self.assertIn("/usr/bin/docker",str(output.call_args_list))

    def test_correct_daemon_ip_without_reconnecting(self):
        ui=Mock()
        ui.ask.side_effect=["192.0.2.5:22","","demo.test:22"]
        self.assertEqual(ht.destination(ui,"demo.test"),"demo.test")
        ui.ask.side_effect=["demo.test:0","[demo.test]:2222"]
        self.assertEqual(ht.destination(ui,""),"[demo.test]:2222")

    def test_local_pin_uses_public_file(self):
        fp="SHA256:"+"a"*43
        with patch.object(ht.Path,"lstat",return_value=Mock(st_uid=0,st_mode=0o100644)), \
             patch.object(ht,"command",return_value=(0,("256 "+fp).encode())) as run:
            self.assertEqual(ht.local_pin(),fp)
            self.assertTrue(run.call_args.args[0][-1].endswith(".pub"))

    def test_workstation_key_is_bound_to_host(self):
        fp="SHA256:"+"+"*43
        hints={"host":"demo.test","fingerprint":fp}
        ui=Mock()
        ui.ask.side_effect=["jenkins","node","demo.test",""]
        with (patch.object(ht.os,"geteuid",return_value=0,create=True),
              patch.object(ht,"as_user",return_value=([],None)),
              patch.object(ht,"daemon",return_value=["docker"]),
              patch.object(ht.platform,"node",return_value="node"),
              patch.object(ht,"inspect",return_value=False),
              patch.object(ht,"fetch_verified",return_value=b"sample") as fetch,
              patch.object(ht,"DEST") as dest,patch.object(ht,"command") as run):
            dest.parent.resolve.return_value=dest.parent
            dest.parent.stat.return_value.st_uid=0
            dest.parent.stat.return_value.st_mode=0o755
            ht.guide(ui,hints)
            fetch.assert_called_once_with("demo.test",fp)
            run.assert_not_called()
            ui.ask.side_effect=["jenkins","node","other.test","USE",""]
            ht.guide(ui,hints)
            self.assertEqual(fetch.call_count,1)
