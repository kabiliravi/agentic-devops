"""No live VirtualBox, process changes or service calls."""
from contextlib import ExitStack
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock
from uuid import uuid4

import vm_sessions as s


class Sessions(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.uid = str(uuid4())
        folder = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.cfg = folder/"vm.vbox"
        self.cfg.write_text("test")
        self.user = SimpleNamespace(pw_uid=1000, pw_name="owner", pw_dir="/home/owner")
        self.root = SimpleNamespace(pw_uid=0, pw_name="root")
        self.mock(s.ctl, "owner", new=self.user)
        self.mock(s.pwd, "getpwuid", return_value=self.root)

    def mock(self, obj, key, **kw):
        return self.stack.enter_context(patch.object(obj, key, **kw))

    def test_process_match_excludes_manager_and_other_guests(self):
        for pid, name, arg in [("11", "VBoxHeadless", self.uid), ("12", "VBoxSVC", self.uid),
                               ("13", "VirtualBoxVM", "another")]:
            task = self.cfg.parent/pid
            task.mkdir()
            (task/"comm").write_text(name)
            (task/"status").write_text("Uid: 0 1000 0 0\nPPid: 1")
            (task/"cmdline").write_bytes((name+"\0--startvm\0"+arg+"\0").encode())
        self.assertEqual(s.processes(self.uid, "test", self.cfg.parent), [(1000, "11")])

    def test_inventory_restores_context_on_error(self):
        self.mock(s.host, "registry", return_value={self.uid: self.cfg})
        row = '"vm" {'+self.uid+'}'
        self.mock(s.ctl, "command", side_effect=[row, row, 'VMState="poweroff"'])
        with self.assertRaisesRegex(ValueError, "identity"):
            s.inventory(self.root, self.uid, self.cfg)
        self.assertIs(s.ctl.owner, self.user)

    def test_compare_both_accounts(self):
        self.mock(s, "journal_summary")
        self.mock(s.ctl, "root_owner")
        self.mock(s, "xmlinfo", return_value=(self.uid, {"name": "vm"}))
        self.mock(s.host, "service_check", return_value=None)
        self.mock(s, "service", return_value={"LoadState": "not-found"})
        inventory = self.mock(s, "inventory")
        processes = self.mock(s, "processes")
        cfg = Mock()
        cfg.stat.return_value.st_uid = 1000
        for states, matches, expected in (
            (["poweroff", "running"], [(1000, "11")], ("running", "11")),
            (["running", "poweroff"], [(0, "22")], ("handoff", "22")),
            (["poweroff", "poweroff"], [], ("poweroff", None)),
            (["running", "running"], [(0, "22"), (1000, "11")], None),
            (["running", "poweroff"], [(1000, "11")], None),
            (["running", "poweroff"], [], None),
            ([PermissionError(), "poweroff"], [], None)):
            inventory.side_effect = states
            processes.return_value = matches
            if expected:
                self.assertEqual(s.audit(self.uid, cfg, self.user), expected)
            else:
                with self.assertRaises(ValueError):
                    s.audit(self.uid, cfg, self.user)

    def test_detached_process_is_never_permission_to_start(self):
        self.mock(s, "journal_summary")
        self.mock(s.ctl, "root_owner")
        self.mock(s, "xmlinfo", return_value=(self.uid, {"name": "vm"}))
        self.mock(s.host, "service_check", return_value=Path("unit"))
        self.mock(s, "service", return_value={"LoadState": "loaded", "User": "1000", "ActiveState": "failed"})
        self.mock(s, "inventory", return_value="poweroff")
        processes = self.mock(s, "processes", return_value=[(0, "22")])
        cfg = Mock()
        cfg.stat.return_value.st_uid = 1000
        with self.assertRaisesRegex(ValueError, "disagree"):
            s.audit(self.uid, cfg, self.user)
        self.assertEqual(s.audit(self.uid, cfg, self.user, power=True), ("detached", "22"))
        for matches in ([(0, "22"), (1000, "23")], [(1001, "24")]):
            processes.return_value = matches
            with self.assertRaisesRegex(ValueError, "disagree"):
                s.audit(self.uid, cfg, self.user, power=True)

    def handoff(self):
        return s.recover(self.uid, self.cfg, self.user, self.cfg.parent, ("handoff", "22"), Mock())

    def test_cancel_does_nothing(self):
        stop = self.mock(s.ctl, "operate")
        start = self.mock(s.host, "transition")
        with patch("builtins.input", return_value=""), self.assertRaisesRegex(ValueError, "cancelled"):
            self.handoff()
        stop.assert_not_called()
        start.assert_not_called()

    def test_handoff_rechecks_and_starts_once(self):
        self.mock(s.host, "disk_check")
        self.mock(s.host, "service_check", return_value=None)
        self.mock(s.host, "check_config", return_value={"VMState": "poweroff"})
        self.mock(Path, "is_char_device", return_value=True)
        self.mock(s.ctl, "check_state", return_value={"VMState": "running", "acpi": "on"})
        audit = self.mock(s, "audit")
        actions = []
        self.mock(s.ctl, "operate", side_effect=lambda uid, action, cfg: actions.append((action, s.ctl.owner.pw_uid)))
        self.mock(s.host, "transition", side_effect=lambda uid, cfg, account, action: actions.append((action, s.ctl.owner.pw_uid)))
        with patch("builtins.input", return_value="HANDOFF "+self.uid):
            audit.side_effect = [("handoff", "99")]
            with self.assertRaisesRegex(ValueError, "changed"):
                self.handoff()
            self.assertEqual(actions, [])
            audit.side_effect = [("handoff", "22"), ("running", "22")]
            with self.assertRaisesRegex(ValueError, "Shutdown"):
                self.handoff()
            self.assertEqual(actions, [("stop", 0)])
            actions.clear()
            audit.side_effect = [("handoff", "22"), ("poweroff", None), ("running", "31")]
            self.handoff()
            self.assertEqual(actions, [("stop", 0), ("start", 1000)])

    def test_service_and_owner_must_agree(self):
        self.mock(s, "journal_summary")
        self.mock(s.ctl, "root_owner")
        self.mock(s, "xmlinfo", return_value=(self.uid, {"name": "vm"}))
        self.mock(s.host, "service_check", return_value=Path("unit"))
        self.mock(s, "inventory", side_effect=["running", "poweroff"] * 2)
        self.mock(s, "processes", return_value=[(0, "22")])
        service = self.mock(s, "service")
        cfg = Mock()
        cfg.stat.return_value.st_uid = 1000
        for user, msg in (("0", "owner differ"), ("1000", "active without")):
            service.return_value = {"LoadState": "loaded", "User": user, "ActiveState": "active"}
            with self.assertRaisesRegex(ValueError, msg):
                s.audit(self.uid, cfg, self.user)

    def test_filtered_open_files_and_elapsed(self):
        task = self.cfg.parent/"123"
        fd = task/"fd"
        fd.mkdir(parents=True)
        (task.parent/"uptime").write_text("124.25 0")
        (task/"stat").write_text("123 (VM task) " + "0 "*19 + "400")
        with patch.object(s.os, "sysconf", return_value=100):
            summary = s.process_details(task, {"State": "S (sleeping)"}, 1000)
        self.assertIn("0:02:00", summary)
        self.assertIn("sleeping", summary)
        for i, name in enumerate(("data.vdi", "guest.vbox", "VBox.log", "private.txt")):
            (fd/str(i)).symlink_to("/sample/"+name)
        with patch.object(s, "print") as output:
            s.open_vm_files(task)
        self.assertEqual(output.call_count, 3)
        self.assertNotIn("private.txt", str(output.call_args_list))

    def test_journal_uses_current_boot_and_redacts(self):
        event = {"__REALTIME_TIMESTAMP": "1700000000000000",
                 "MESSAGE": "ValueError: State not confirmed in time. confidential"}
        run = self.mock(s.ctl, "command", return_value=s.json.dumps(event)+"\ninvalid")
        output = self.mock(s, "print")
        s.journal_summary(self.uid)
        for arg in ("-b", "-n", "25", s.ctl.name(self.uid)+".service"):
            self.assertIn(arg, run.call_args.args)
        self.assertIn("Timed out", str(output.call_args_list))
        self.assertNotIn("confidential", str(output.call_args_list))
