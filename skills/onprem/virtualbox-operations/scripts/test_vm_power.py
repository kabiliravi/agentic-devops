"""Disposable fixture and mocked power tests. No live signals or VM operations."""
from contextlib import ExitStack
import os
from pathlib import Path
import pwd
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch, Mock
import uuid

import guest_power as guest
import vm_power as power
import resources_vm as resources


class Power(unittest.TestCase):
    def test_correct_guest_input_before_ssh(self):
        with patch("builtins.input", side_effect=["bad\x7f", "192.0.2.1", "a@192.0.2.999", "a@192.0.2.1"]):
            self.assertEqual(power.guest_endpoint(), "a@192.0.2.1")

    def test_probe_failure_redacts_stderr(self):
        result = SimpleNamespace(returncode=255, stdout="", stderr="private Host key verification failed")
        with patch.object(power.subprocess, "run", return_value=result) as run:
            with self.assertRaisesRegex(ValueError, "untrusted") as error:
                power.guest("demo", "probe", self.uid)
            self.assertNotIn("private", str(error.exception))
            run.assert_called_once()

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.uid = str(uuid.uuid4())
        self.folder = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.cfg = self.folder/"guest.vbox"
        self.cfg.write_text("test")
        self.account = pwd.getpwuid(os.getuid())
        self.evidence = ("detached", "42")

    def mock(self, obj, attr, **kw):
        return self.stack.enter_context(patch.object(obj, attr, **kw))

    def test_guest_identity(self):
        for value in (self.uid, str(uuid.UUID(bytes_le=uuid.UUID(self.uid).bytes))):
            guest.verify_guest(self.uid, "physical", value, "guest", "oracle")
        for value, name, kind in [(self.uid, "physical.example", "oracle"),
                                  (str(uuid.uuid4()), "guest", "oracle"), (self.uid, "guest", "none")]:
            with self.assertRaises(ValueError):
                guest.verify_guest(self.uid, "physical", value, name, kind)

    def test_guest_shutdown_requires_identity(self):
        self.mock(guest.os, "geteuid", return_value=0)
        self.mock(guest.socket, "gethostname", return_value="guest")
        self.mock(guest.subprocess, "check_output", return_value="oracle")
        shutdown = self.mock(guest.subprocess, "run")
        read = self.mock(Path, "read_text", return_value=str(uuid.uuid4()))
        with self.assertRaises(ValueError):
            guest.main("shutdown", self.uid, "physical")
        read.return_value = self.uid
        guest.main("probe", self.uid, "physical")
        self.assertEqual(shutdown.call_count, 2)
        shutdown.reset_mock()
        guest.main("shutdown", self.uid, "physical")
        shutdown.assert_called_once_with(["/usr/bin/systemctl", "--no-block", "poweroff"], check=True)

    def test_ssh_drop_is_not_retried_on_shutdown(self):
        run = self.mock(power.subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=255))
        with self.assertRaisesRegex(ValueError, "unconfirmed"):
            power.guest("test", "shutdown", self.uid, wait=True)
        self.assertEqual(run.call_count, 1)
        self.assertIn("-oStrictHostKeyChecking=yes", run.call_args.args[0])

    def test_signal_bound_to_verified_process(self):
        evidence = self.mock(power.sessions, "audit", return_value=self.evidence)
        identity = self.mock(power, "identify", return_value="same")
        send = self.mock(power.signal, "pidfd_send_signal", create=True)
        wait = self.mock(power, "wait_exit")
        released = self.mock(power, "offline")
        transition = self.mock(power.host, "transition")
        args = (self.uid, self.cfg, self.account, self.evidence, 999, Path("42"), "same")
        with patch("builtins.input", return_value=""):
            with self.assertRaisesRegex(ValueError, "Cancelled"):
                power.emergency(*args, "7", self.folder)
        with self.assertRaisesRegex(ValueError, "does not control"):
            power.emergency(*args, "5", self.folder)
        self.mock(power, "confirm")
        evidence.return_value = ("detached", "43")
        with self.assertRaisesRegex(ValueError, "session changed"):
            power.emergency(*args, "7", self.folder)
        evidence.return_value = self.evidence
        identity.return_value = "different"
        with self.assertRaisesRegex(ValueError, "process changed"):
            power.emergency(*args, "6", self.folder)
        send.assert_not_called()
        identity.return_value = "same"
        for key, sig in (("6", power.signal.SIGTERM), ("7", power.signal.SIGKILL)):
            power.emergency(*args, key, self.folder)
            send.assert_called_with(999, sig)
        self.assertEqual(wait.call_count, 2)
        self.assertEqual(released.call_count, 2)
        transition.assert_not_called()

    def test_no_escalation_after_timeout(self):
        self.mock(power.select, "poll").return_value.poll.return_value = []
        send = self.mock(power.signal, "pidfd_send_signal", create=True)
        with self.assertRaisesRegex(ValueError, "No escalation"):
            power.wait_exit(999, 1)
        send.assert_not_called()

    def test_terminal_login(self):
        result = SimpleNamespace(stdout=f"banner\r\nVERIFIED {self.uid} 2\r\n", returncode=0)
        ssh = self.mock(power, "terminal_ssh", return_value=result)
        self.assertEqual(power.guest(power.TerminalLogin("demo"), "probe", self.uid), 2)
        args = ssh.call_args.args[0]
        self.assertIn("-oStrictHostKeyChecking=yes", args)
        self.assertIn("-tt", args)
        self.assertIn("sudo /usr/bin/python3 -I -c", args[-1])
        self.assertNotIn("sudo -n", args[-1])

    def test_detached_cpu_change(self):
        self.cpu_trial(False)

    def test_disconnect_checks_offline_without_edit(self):
        self.cpu_trial(True)

    def cpu_trial(self, disconnect):
        self.mock(resources.os, "geteuid", return_value=0)
        self.mock(power.ctl, "owner")
        self.mock(power.host, "registry", return_value={self.uid: self.cfg})
        states = iter(["detached", "detached", "poweroff", "poweroff", "poweroff", "poweroff",
                       "poweroff", "running"])
        def state(*args, **kw):
            value = next(states)
            return (value, None if value == "poweroff" else "42")
        self.mock(power.sessions, "audit", side_effect=state)
        self.mock(power.ctl, "command", return_value=f'UUID="{self.uid}"\nCfgFile="{self.cfg}"\ncpus=2\nioapic="on"')
        self.mock(power.os, "pidfd_open", create=True, return_value=999)
        self.mock(power.os, "close")
        self.mock(resources.hints, "host_addresses", return_value=[])
        self.mock(power, "identify", return_value=(0, "stamp", (self.cfg,)))
        remote = self.mock(power, "guest", side_effect=[2, power.ShutdownUnconfirmed()] if disconnect else [2, 2, 4])
        self.mock(Path, "is_char_device", return_value=True)
        self.mock(power, "xmlinfo", return_value=(self.uid, {"cpus": "2"}))
        self.mock(power, "wait_exit")
        self.mock(resources, "restart_check")
        self.mock(resources, "cpu_limit", return_value=8)
        self.mock(resources, "preview")
        self.mock(power.host, "service_check", return_value=None)
        self.mock(power.host, "disk_check")
        old = dict(VMState="poweroff", cpus="2", ioapic="on")
        new = dict(old, cpus="4")
        self.mock(power.host, "check_config", side_effect=[old, old, old, old, new])
        self.mock(power.ctl, "check_state", return_value=new)
        change = self.mock(resources, "vbox")
        start = self.mock(power.host, "transition", return_value=dict(new, VMState="running"))
        answers = [power.socket.gethostname(), self.account.pw_name, "1", "3", "test", "2", "4", "no",
                   "STOP FOR CPU "+self.uid, "APPLY "+self.uid]
        if disconnect:
            answers[5] = "1"
            with patch("builtins.input", side_effect=answers), self.assertRaisesRegex(ValueError, "verified offline"):
                resources.main(self.folder, power=True)
            self.assertEqual(remote.call_count, 2)
            power.wait_exit.assert_called_once_with(999, 180)
            power.host.disk_check.assert_called_with(self.cfg, self.account)
            change.assert_not_called()
            start.assert_not_called()
            return
        with patch("builtins.input", side_effect=answers):
            resources.main(self.folder, power=True)
        change.assert_called_once_with("modifyvm", self.uid, "--cpus", "4")
        start.assert_called_once_with(self.uid, self.cfg, self.account, "start")
        self.assertEqual([call.args[1] for call in remote.call_args_list], ["probe", "shutdown", "probe"])

    def test_process_requires_uuid_executable_and_disk(self):
        task = self.folder/"task"
        (task/"fd").mkdir(parents=True)
        exe = self.folder/"VBoxHeadless"
        exe.touch(mode=0o700)
        substitute = Mock()
        substitute.stat.return_value = SimpleNamespace(st_uid=0, st_mode=0o755)
        self.mock(power, "HEADLESS", new=substitute)
        self.mock(Path, "samefile", return_value=True)
        (task/"status").write_text("Uid: 0 0 0 0\n")
        (task/"stat").write_text("42 (guest) " + "0 "*19 + "90")
        self.cfg.write_text(f'<VirtualBox><Machine uuid="{{{self.uid}}}"><MediaRegistry><HardDisks>'
                            '<HardDisk uuid="disk" location="test.vdi"/></HardDisks></MediaRegistry>'
                            '<Hardware><AttachedDevice type="HardDisk"><Image uuid="disk"/>'
                            '</AttachedDevice></Hardware></Machine></VirtualBox>')
        disk = self.folder/"test.vdi"
        disk.touch()
        (task/"cmdline").write_bytes(b"VBoxHeadless\0--startvm\0wrong\0")
        with self.assertRaisesRegex(ValueError, "UUID"):
            power.identify(task, self.uid, self.cfg, self.account)
        (task/"cmdline").write_bytes(("VBoxHeadless\0--startvm\0"+self.uid+"\0").encode())
        with self.assertRaisesRegex(ValueError, "expected virtual disk"):
            power.identify(task, self.uid, self.cfg, self.account)
        (task/"fd"/"4").symlink_to(disk)
        self.assertEqual(power.identify(task, self.uid, self.cfg, self.account), (0, "90", (disk,)))
        with patch.object(Path, "samefile", return_value=False), self.assertRaisesRegex(ValueError, "executable"):
            power.identify(task, self.uid, self.cfg, self.account)
