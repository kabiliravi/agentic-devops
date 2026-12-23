"""Per-launch defaults. No guest or SSH sessions."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
import uuid

import prompt_defaults as hints


class Defaults(unittest.TestCase):
    def test_edit_cancel_and_approval(self):
        from backup_prompts import confirm
        with patch("builtins.input", side_effect=["", "changed", "-", ""]):
            self.assertEqual(hints.prompt("Login", "suggested"), "suggested")
            self.assertEqual(hints.prompt("Login", "suggested"), "changed")
            with self.assertRaises(ValueError):
                hints.prompt("Login", "suggested")
            self.assertFalse(confirm("Approval", "APPLY"))
        with self.assertRaises(ValueError):
            hints.remember("host", password="never")

    def test_shared_across_helpers_and_removed_after_exit(self):
        with hints.session():
            path = Path(os.environ[hints.ENV])
            hints.connected("guest1", "alice@192.0.2.4")
            out = subprocess.check_output([sys.executable, "-B", "-E", "-s", "-c",
                                           'import prompt_defaults as p; print(p.destination("guest1",{}))'],
                                          cwd=Path(__file__).parent, text=True)
            self.assertEqual(out.strip(), "alice@192.0.2.4")
            self.assertFalse(hints.get("guest2", "endpoint"))
            with patch.object(hints.socket, "gethostname", return_value="other-host.example"):
                self.assertFalse(hints.get("guest1", "endpoint"))
        self.assertFalse(path.exists())

    def test_persistent_launch_and_forget(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, patch("pathlib.Path.home", return_value=Path(tmp)):
            with hints.session(persistent=True):
                hints.connected("vm1", "alice@192.0.2.4")
            with hints.session(persistent=True):
                self.assertEqual(hints.destination("vm1", {}), "alice@192.0.2.4")
                hints.forget()
                self.assertEqual(hints.get("vm1", "endpoint"), "")

    def test_default_follows_uuid_not_menu_position(self):
        with hints.session():
            hints.selected("a", "operator")
            self.assertEqual(hints.vm_index(["b", "a"], "operator"), "2")
            self.assertEqual(hints.vm_index(["b", "c"], "operator"), "")
            self.assertEqual(hints.vm_index(["only"], "operator"), "1")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Debian owner selection")
    def test_reuse_owner_and_vm_after_audit(self):
        import pwd
        login = pwd.getpwuid(os.geteuid()).pw_name
        with hints.session(), patch("builtins.input", return_value=""):
            hints.selected("vm-a", login)
            account = hints.owner(lambda user: self.fail("Owner selection lost"))
            self.assertEqual(account.pw_name, login)
            self.assertEqual(hints.vm_index(["vm-b", "vm-a"], login), "2")

    def test_wrong_physical_host_rejected(self):
        with patch.object(hints, "host_addresses", return_value=["192.0.2.10"]), \
             patch("builtins.input", side_effect=["", "192.0.2.10", "192.0.2.20"]):
            hints.confirm_host()
            hints.confirm_host()
            with self.assertRaisesRegex(ValueError, "Different host"):
                hints.confirm_host()

    @unittest.skipUnless(sys.platform.startswith("linux"), "Debian guest discovery")
    def test_guest_properties(self):
        data = dict(macaddress1="080027000001", CfgFile=__file__)
        uid = str(uuid.uuid4())
        props = """Name: /VirtualBox/GuestInfo/Net/0/MAC, value: 080027000001, timestamp: 1
Name: /VirtualBox/GuestInfo/Net/0/V4/IP, value: 192.0.2.5, timestamp: 1
Name: /VirtualBox/GuestInfo/OS/LoggedInUsersList, value: alice, timestamp: 1"""
        with hints.session(), patch.object(hints.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, props)):
            self.assertEqual(hints.destination(uid, data), "alice@192.0.2.5")
            hints.connected(uid, "devops@192.0.2.6")
            self.assertEqual(hints.destination(uid, data), "devops@192.0.2.6")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Debian neighbor discovery")
    def test_neighbor_unique_mac(self):
        data = dict(macaddress1="080027000001")
        rows = [dict(dst="192.0.2.5", lladdr="08:00:27:00:00:01")]
        with patch.object(hints.subprocess, "check_output") as ip:
            ip.return_value = json.dumps(rows)
            self.assertEqual(hints.discover(str(uuid.uuid4()), data), "192.0.2.5")
            ip.return_value = json.dumps(rows + [dict(rows[0], dst="192.0.2.6")])
            self.assertEqual(hints.discover(str(uuid.uuid4()), data), "")
