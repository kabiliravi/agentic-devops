"""Offline resource workflow tests with simulated hypervisor and SSH calls."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, call
import uuid

import guest_volume as guest
import resources_vm as vm


class Resources(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.cfg = self.folder/"guest.vbox"
        self.cfg.write_text('<VirtualBox><Machine><Hardware><StorageControllers>'
                            '<StorageController name="SATA" type="AHCI" PortCount="1">'
                            '<AttachedDevice port="0" type="HardDisk"/>'
                            '</StorageController></StorageControllers></Hardware></Machine></VirtualBox>')
        audit = patch.object(vm.vm_sessions, "audit", return_value=("running", "123"))
        self.audit = audit.start()
        self.addCleanup(audit.stop)
        self.uid = str(uuid.uuid4())
        self.fs = str(uuid.uuid4())
        self.medium = str(uuid.uuid4())
        self.disk = self.folder/("data-"+self.fs+".vdi")
        self.vol = dict(machine=self.uid, name="data", fs=self.fs, medium=self.medium, gib=10)
        (self.folder/"data.json").write_text(json.dumps(self.vol))

    def test_cpu_ram(self):
        for option, key, amount in [("1", "cpus", "1"), ("2", "memory", "2048")]:
            with patch("builtins.input", side_effect=[option, amount]):
                self.assertEqual(vm.settings({}), {key: amount})

    def test_invalid_cpu(self):
        with patch("builtins.input", side_effect=["1", "0"]), self.assertRaises(ValueError):
            vm.settings({})

    @patch.object(vm, "vbox")
    def test_network(self, run):
        run.return_value = "Name:            eth0\n"
        with patch("builtins.input", side_effect=["4", "1", "2", "1"]):
            vm.modify(self.uid, vm.settings({"nic2": "nat"}))
        run.assert_called_with("modifyvm", self.uid, "--nic2", "bridged", "--bridge-adapter2", "eth0")
        with patch("builtins.input", side_effect=["3", "1", "1"]):
            vm.modify(self.uid, vm.settings({"nic1": "bridged"}))
        run.assert_called_with("modifyvm", self.uid, "--nic-type1", "virtio")

    @patch.object(vm, "vbox")
    def test_sata_growth(self, run):
        ctrl, count, used = vm.sata(self.cfg)
        vm.attach(self.uid, ctrl, count, vm.port_for(used), self.disk)
        self.assertEqual(run.call_args_list, [
            call("storagectl", self.uid, "--name", "SATA", "--portcount", 2),
            call("storageattach", self.uid, "--storagectl", "SATA", "--port", 1,
                 "--device", 0, "--type", "hdd", "--medium", self.disk)])
        self.assertIsNone(vm.port_for(set(range(30))))
        with self.assertRaises(ValueError):
            vm.port_for(set())

    @patch("builtins.input", return_value="1")
    def test_never_detach_port_zero(self, _):
        with self.assertRaises(ValueError):
            vm.volume_plan("Unmount", self.folder, self.cfg,
                           {'"SATA-ImageUUID-0-0"': self.medium}, self.uid)

    @patch("builtins.input", return_value="1")
    def test_reattach_identity(self, _):
        parked = vm.parked(self.disk)
        parked.write_bytes(bytes(392)+uuid.UUID(self.medium).bytes_le)
        result = vm.volume_plan("Reattach", self.folder, self.cfg, {}, self.uid)
        self.assertEqual(result[1], self.disk)
        parked.write_bytes(bytes(408))
        with self.assertRaises(ValueError):
            vm.volume_plan("Reattach", self.folder, self.cfg, {}, self.uid)

    def test_fstab_round_trip(self):
        old = "# keep\nUUID=abc / ext4 defaults 0 1\n"
        new = guest.edit(old, self.fs, "/mnt/data", True)
        self.assertEqual(new, guest.edit(new, self.fs, "/mnt/data", True))
        self.assertEqual(old, guest.edit(new, self.fs, "/mnt/data", False))
        self.assertIn("nofail", new)

    def test_foreign_entry(self):
        with self.assertRaises(ValueError):
            guest.edit("/dev/sda1 /mnt/data ext4 defaults 0 2\n", self.fs, "/mnt/data", True)

    @patch.object(vm.subprocess, "run")
    def test_guest_ssh(self, run):
        run.return_value.returncode = 0
        vm.guest("guest", "probe", self.vol)
        args = run.call_args.args[0]
        self.assertIn("-oStrictHostKeyChecking=yes", args)
        self.assertEqual(args[-4:], ["probe", self.uid, self.fs, "data"])
        self.assertNotIn("mkfs", run.call_args.kwargs["input"])

    def test_full_storage_cycle(self):
        from contextlib import ExitStack
        import pwd
        account = pwd.getpwuid(0)
        online = dict(VMState="running", cpus="2", memory="4096")
        offline = dict(online, VMState="poweroff")
        folder = self.folder/self.uid
        with ExitStack() as stack:
            def mock(obj, key, **kwargs):
                return stack.enter_context(patch.object(obj, key, **kwargs))
            mock(vm.os, "geteuid", return_value=0)
            mock(vm.ctl, "owner")
            mock(vm.host, "registry", return_value={self.uid: self.cfg})
            mock(vm, "preflight")
            mock(vm.host, "service_check")
            mock(vm.host, "disk_check")
            transition = mock(vm.host, "transition")
            check = mock(vm.host, "check_config")
            ssh = mock(vm, "guest")
            mock(vm, "create")
            attach = mock(vm, "attach")
            mock(vm, "move")
            mock(vm.shutil, "disk_usage", return_value=vm.shutil._ntuple_diskusage(10**11, 0, 10**11))
            mock(vm.uuid, "uuid4", side_effect=[uuid.UUID(self.fs), uuid.UUID(self.medium)])
            first = [vm.socket.gethostname(), account.pw_name, "1"]
            last = ["guest", "no", "APPLY "+self.uid]
            attached = dict(offline, **{'"SATA-ImageUUID-1-0"': self.medium, '"SATA-1-0"': str(self.disk)})
            self.audit.side_effect = [("running", "123"), ("running", "123"), ("poweroff", None)] * 2
            check.side_effect = [online, online, offline, attached]
            with patch("builtins.input", side_effect=first+["5", "data", "10"]+last):
                vm.main(self.folder)
            self.assertEqual(attach.call_args.args[-1], self.disk)
            self.assertEqual([c.args[1] for c in ssh.call_args_list], ["probe", "mount"])
            self.assertTrue((folder/"data.json").is_file())
            self.cfg.write_text(self.cfg.read_text().replace('PortCount="1"', 'PortCount="2"')
                                .replace('</StorageController>', '<AttachedDevice port="1"/></StorageController>'))
            live = dict(attached, VMState="running")
            check.side_effect = [live, live, attached, offline]
            with patch("builtins.input", side_effect=first+["6", "1"]+last):
                vm.main(self.folder)
            self.assertIsNone(attach.call_args.args[-1])
            self.assertEqual(ssh.call_args.args[1], "remove")
            self.assertEqual([c.args[-1] for c in transition.call_args_list], ["stop", "start"]*2)

    @patch.object(vm, "cpu_limit", return_value=8)
    def test_cpu_preflight_blocks_bad_settings(self, limit):
        for field, value in (("acpi", "off"), ("ioapic", "off"), ("cpuhotplug", "on")):
            data = dict(VMState="running", cpus="2", acpi="on", ioapic="on")
            data[field] = value
            with patch.object(vm.host, "service_check", return_value=None), self.assertRaises(ValueError):
                vm.preflight(self.uid, self.cfg, None, data, {"cpus": "4"})

    def test_cpu_change_from_two_to_four(self):
        from contextlib import ExitStack
        import pwd
        account = pwd.getpwuid(0)
        online = dict(VMState="running", cpus="2", memory="4096", acpi="on", ioapic="on")
        offline = dict(online, VMState="poweroff")
        args = [vm.socket.gethostname(), account.pw_name, "1", "1", "4", "no", "APPLY "+self.uid]
        with ExitStack() as stack:
            def mock(obj, key, **kwargs):
                return stack.enter_context(patch.object(obj, key, **kwargs))
            mock(vm.os, "geteuid", return_value=0)
            mock(vm.ctl, "owner")
            mock(vm.host, "registry", return_value={self.uid: self.cfg})
            mock(vm.host, "service_check", return_value=None)
            disks = mock(vm.host, "disk_check")
            mock(vm, "cpu_limit", return_value=8)
            kvm = mock(vm, "restart_check", side_effect=ValueError("KVM conflict"))
            transition = mock(vm.host, "transition", side_effect=[offline, dict(online, cpus="4")])
            check = mock(vm.host, "check_config", return_value=online)
            mock(vm.ctl, "check_state", return_value=dict(offline, cpus="4"))
            command = mock(vm, "vbox")
            with patch("builtins.input", side_effect=args), self.assertRaisesRegex(ValueError, "KVM"):
                vm.main(self.folder)
            transition.assert_not_called()
            command.assert_not_called()
            kvm.side_effect = None
            self.audit.side_effect = [("running", "123"), ("running", "123"), ("poweroff", None)]
            check.side_effect = [online, online, offline]
            with patch("builtins.input", side_effect=args):
                vm.main(self.folder)
            self.assertEqual([c.args[-1] for c in transition.call_args_list], ["stop", "start"])
            command.assert_called_once_with("modifyvm", self.uid, "--cpus", "4")
            self.assertEqual(disks.call_count, 3)
            undo = json.loads((self.folder/self.uid/"settings.undo").read_text())
            self.assertEqual(undo["before"], {"cpus": "2"})

            self.audit.side_effect = None
            args[-2] = "yes"
            transition.reset_mock()
            transition.side_effect = [dict(online, cpus="4")]
            command.reset_mock()
            mock(vm.shutil, "which", return_value="/test")
            backup = mock(vm.vm_backup, "backup_selected", return_value=None)
            checksum = mock(vm.vm_backup, "verify")
            mock(vm.vm_backup.backup_mount, "detach")
            check.side_effect = [online, online]
            with patch("builtins.input", side_effect=args), self.assertRaisesRegex(ValueError, "Backup cancelled"):
                vm.main(self.folder)
            command.assert_not_called()
            transition.assert_not_called()
            backup.return_value = (self.folder, "device")
            checksum.side_effect = ValueError("Archive checksum mismatch")
            check.side_effect = [online, online]
            with patch("builtins.input", side_effect=args), self.assertRaisesRegex(ValueError, "checksum"):
                vm.main(self.folder)
            command.assert_not_called()
            checksum.side_effect = None
            self.audit.side_effect = [("running", "123"), ("running", "123"), ("poweroff", None)]
            check.side_effect = [online, online, offline]
            with patch("builtins.input", side_effect=args):
                vm.main(self.folder)
            self.assertEqual(backup.call_args.args[:3], (self.uid, self.cfg, account))
            self.assertEqual([c.args[-1] for c in transition.call_args_list], ["start"])
            command.assert_called_once_with("modifyvm", self.uid, "--cpus", "4")

    @patch.object(vm.ctl, "command")
    def test_preview_before_resource_selection(self, command):
        import io
        command.return_value = "Capacity:       65536 MBytes\nSize on disk:   8192 MBytes\n"
        self.cfg.write_text(self.cfg.read_text().replace(
            'type="HardDisk"/>', f'type="HardDisk"><Image uuid="{{{self.medium}}}"/></AttachedDevice>'))
        data = dict(name="demo", VMState="running", cpus="2", memory="16384",
                    nic1="bridged", nictype1="virtio", bridgeadapter1="test0")
        data['"SATA-ImageUUID-0-0"'] = self.medium
        data['"SATA-0-0"'] = "demo.vdi"
        with patch("sys.stdout", new_callable=io.StringIO) as out, patch("builtins.input", return_value="0"):
            vm.preview(self.uid, self.cfg, data)
            self.assertIsNone(vm.settings(data))
        report = out.getvalue()
        for value in ("demo", self.uid, "running", "vCPUs 2", "16 GiB", "65536 MBytes",
                      "8192 MBytes", "demo.vdi", "virtio", "bridged", "test0"):
            self.assertLess(report.index(value), report.index("Which resource"))
        command.assert_called_once_with(vm.ctl.VBOX, "showmediuminfo", "disk", self.medium, timeout=15)
        data['"SATA-ImageUUID-0-0"'] = self.uid
        with self.assertRaisesRegex(ValueError, "Live disk differs"):
            vm.preview(self.uid, self.cfg, data)

    def test_missing_medium_sizes_are_unknown(self):
        with patch.object(vm.ctl, "command", side_effect=ValueError("inaccessible")):
            self.assertEqual(vm.medium_sizes(self.medium), ("unknown", "unknown"))

    def test_preview_only_never_changes_vm(self):
        import pwd
        from contextlib import ExitStack
        owner = pwd.getpwuid(0)
        with ExitStack() as stack:
            def mock(obj, key, **kwargs):
                return stack.enter_context(patch.object(obj, key, **kwargs))
            mock(vm.os, "geteuid", return_value=0)
            mock(vm.ctl, "owner")
            mock(vm.host, "registry", return_value={self.uid: self.cfg})
            mock(vm.host, "service_check")
            mock(vm.host, "check_config", return_value=dict(VMState="running", cpus="2", memory="4096"))
            transition = mock(vm.host, "transition")
            modify = mock(vm, "vbox")
            with patch("builtins.input", side_effect=[vm.socket.gethostname(), owner.pw_name, "1", "0"]):
                vm.main(self.folder)
            transition.assert_not_called()
            modify.assert_not_called()
            self.assertFalse((self.folder/self.uid/"settings.undo").exists())

    def test_back_from_cpu_and_backup_keeps_vm_selection(self):
        import pwd
        from contextlib import ExitStack
        owner = pwd.getpwuid(0)
        with ExitStack() as stack:
            def mock(obj, key, **kwargs):
                return stack.enter_context(patch.object(obj, key, **kwargs))
            mock(vm.os, "geteuid", return_value=0)
            mock(vm.ctl, "owner")
            registry = mock(vm.host, "registry", return_value={self.uid: self.cfg})
            mock(vm.host, "service_check")
            mock(vm.host, "check_config", return_value=dict(VMState="running", cpus="4", memory="4096"))
            mock(vm, "cpu_limit", return_value=8)
            mock(vm, "preview")
            mock(vm, "preflight")
            transition = mock(vm.host, "transition")
            modify = mock(vm, "vbox")
            backup = mock(vm, "full_backup")
            answers = [vm.socket.gethostname(), owner.pw_name, "1", "1", "B", "1", "2", "B", "M"]
            with patch("builtins.input", side_effect=answers), self.assertRaises(vm.nav.Jump) as jump:
                vm.main(self.folder)
            self.assertEqual(jump.exception.code, vm.nav.MAIN)
            self.assertEqual(registry.call_count, 2)  # Discovery, then selected owner.
            transition.assert_not_called()
            modify.assert_not_called()
            backup.assert_not_called()

    def test_backup_requires_explicit_choice(self):
        with patch("builtins.input", side_effect=["invalid", "YES", "n", ""]):
            self.assertTrue(vm.ask_backup())
            self.assertFalse(vm.ask_backup())
            with self.assertRaisesRegex(ValueError, "Cancelled"):
                vm.ask_backup()

    def test_handoff_exits_before_resource_selection(self):
        from contextlib import ExitStack
        import pwd
        self.audit.return_value = ("handoff", "101")
        with ExitStack() as stack:
            def mock(obj, key, **kwargs):
                return stack.enter_context(patch.object(obj, key, **kwargs))
            mock(vm.os, "geteuid", return_value=0)
            mock(vm.ctl, "owner")
            mock(vm.host, "registry", return_value={self.uid: self.cfg})
            recover = mock(vm.vm_sessions, "recover")
            settings = mock(vm, "settings")
            inputs = [vm.socket.gethostname(), pwd.getpwuid(0).pw_name]
            with patch("builtins.input", side_effect=inputs):
                vm.main(self.folder, selected=self.uid)
            recover.assert_called_once()
            settings.assert_not_called()
            mock(vm.ctl, "root_owner")
            mock(vm.settings_owner, "report")
            self.audit.return_value = ("running", "111")
            with patch("builtins.input", side_effect=inputs + ["1"]):
                vm.main(self.folder, sessions=True)
            recover.assert_called_once()
            settings.assert_not_called()
