import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

import post_boot as p

UID = str(UUID(int=1))
UNIT = "User=1000\nLoadState=loaded\nActiveState=active\nResult=success\nUnitFileState=enabled"


class BootAudit(unittest.TestCase):
    def test_descriptors_and_process_names(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = Path(directory)
            for pid, target in enumerate(("/dev/kvm", "anon_inode:kvm-vm", "/dev/null"), 1):
                task = proc / str(pid)
                (task / "fd").mkdir(parents=True)
                (task / "comm").write_text("qemu-system-x86" if pid == 3 else "other")
                (task / "fd/4").symlink_to(target)
            self.assertEqual(p.processes(proc), ({"1", "2"}, {"3"}, False))
            (proc / "4").mkdir()
            self.assertTrue(p.processes(proc)[2])

    @patch("post_boot.ctl.command")
    def test_unit(self, command):
        for unit, journal, expected in (
                (UNIT, "Started", True),
                (UNIT.replace("active", "failed"), "failed", False),
                (UNIT.replace("enabled", "disabled"), "Started", False),
                (UNIT, "VERR_VMX_IN_VMX_ROOT_MODE", False),
                (UNIT, "VERR_SVM_IN_USE", False)):
            command.side_effect = [unit, journal]
            self.assertEqual(p.service(UID, 1000), expected)
            self.assertIn("-b", command.call_args.args)
        command.side_effect = [UNIT]
        with self.assertRaises(ValueError):
            p.service(UID, 0)

    @patch("post_boot.Path.is_char_device", return_value=True)
    @patch("post_boot.ctl.check_state")
    @patch("post_boot.service")
    @patch("post_boot.kvm")
    def test_verdict(self, kvm, service, state, device):
        cfg = Path(__file__)
        account = SimpleNamespace(pw_uid=cfg.stat().st_uid)
        kvm.return_value = service.return_value = True
        state.return_value = {"VMState": "running"}
        self.assertEqual(p.audit(UID, cfg, account), 0)
        for mock in (kvm, service, state):
            mock.side_effect = PermissionError()
            self.assertEqual(p.audit(UID, cfg, account), 2)
            mock.side_effect = None
        state.return_value = {"VMState": "poweroff"}
        self.assertEqual(p.audit(UID, cfg, account), 2)

    @patch("post_boot.processes")
    @patch("post_boot.Path.is_char_device", return_value=True)
    @patch("post_boot.Path.read_bytes", return_value=b"systemd")
    @patch("post_boot.Path.read_text", return_value="")
    def test_visibility(self, text, binary, device, processes):
        for result in (({"2"}, set(), False), (set(), {"3"}, False), (set(), set(), True)):
            processes.return_value = result
            self.assertFalse(p.kvm())
        processes.return_value = (set(), set(), False)
        self.assertTrue(p.kvm())
        device.return_value = False
        self.assertFalse(p.kvm())

    @patch("automate.ctl.root_owner")
    @patch("automate.socket.gethostname", return_value="host")
    @patch("builtins.input", return_value="host")
    @patch("automate.registry")
    @patch("post_boot.kvm", return_value=False)
    def test_host_only_skips_registry(self, kvm, registry, prompt, host, root):
        import automate
        with patch("sys.argv", ["automate.py", "--post-boot", "--kvm-only"]):
            with self.assertRaises(SystemExit) as result:
                automate.main()
        self.assertEqual(result.exception.code, 2)
        registry.assert_not_called()
