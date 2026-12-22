import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import console_ui
import job_history as jobs
import portable_vm as vm
import workflow


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.history = jobs.History(self.home)

    def test_resume_and_delete(self):
        job = self.history.start("host", "create")
        job.update("Media checked", name="demo", cpu=2)
        with self.assertRaises(ValueError):
            job.update("Unsafe", password="x")
        for status in ("success", "failed"):
            self.history.start("client", "health").finish(status)
        with patch.object(jobs, "ask", side_effect=["/", "demo", "1", "r"]):
            row = jobs.panel(self.history, workflow.LABELS)
        self.assertEqual(row["draft"], {"name": "demo", "cpu": "2"})
        self.history.start("host", "create", row).finish("success")
        self.assertEqual(len(self.history.records()), 3)
        with patch.object(jobs, "ask", side_effect=["x", "1", "d", "b"]), \
                patch("builtins.input", side_effect=["DELETE", "ERASE 1"]):
            jobs.panel(self.history, workflow.LABELS)
        self.assertEqual(len(self.history.records()), 2)
        other = self.history.root / "notes.json"
        other.write_text("keep")
        with patch("builtins.input", side_effect=["DELETE", "", "DELETE", "ERASE 2"]):
            self.history.delete(self.history.records())
            self.assertEqual(len(self.history.records()), 2)
            self.history.delete(self.history.records())
        self.assertFalse(self.history.records())
        self.assertTrue(other.exists())

    def test_interrupted_role(self):
        state = workflow.State("host", workflow.menu("host"), self.home)
        with patch.object(workflow, "State", return_value=state), patch.object(workflow, "local", return_value={"Findings": []}), \
                patch.object(workflow, "prerequisites", return_value=True), \
                patch.object(workflow, "execute", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            workflow.run("host", "create")
        self.assertEqual(self.history.records()[0]["status"], "unfinished")

    def test_retry_password_and_restore_fields(self):
        media = self.home / "test.iso"
        media.write_bytes(b"test")
        job = self.history.start("host", "create")
        user, admin = "test-fixture-1", "test-fixture-2"
        with patch.object(vm, "profile", return_value=("Ubuntu_64", "Ubuntu", None)) as profile, \
                patch.object(vm, "run", return_value="7.2.22"), patch.object(vm, "machines", return_value={}), \
                patch.object(vm, "detect_installer"), patch("sys.stdin.isatty", return_value=True), \
                patch.object(vm, "choose", return_value=2), patch.object(vm.os, "cpu_count", return_value=4), \
                patch.object(vm, "input", side_effect=["?", "demo", str(media), "", "zero", "2", "256", "4096",
                                                     "64", "bad host", "demo.example", "root", "tester"]), \
                patch.object(vm, "password_prompt", side_effect=[user, user, admin]) as passwords, \
                patch.object(vm, "confirm", side_effect=[True, False]), self.assertRaisesRegex(ValueError, "Cancelled"):
            vm.create(job)
        self.assertEqual(passwords.call_count, 3)
        self.assertEqual(job.row["draft"]["login"], "tester")
        self.assertEqual(job.row["draft"]["ram"], "4096")
        stored = self.history.path(job.row["id"]).read_text()
        self.assertNotIn(user, stored)
        self.assertNotIn(admin, stored)
        with patch.object(vm, "run", side_effect=["7.2.22", "ID: Ubuntu_64"]), \
                patch.object(vm, "profile", side_effect=AssertionError), \
                patch.object(vm, "machines", return_value={}), patch.object(vm, "detect_installer"), \
                patch.object(vm.platform, "machine", return_value="AMD64"), \
                patch.object(vm, "choose", side_effect=[0, 2]), patch.object(vm, "input", return_value=""), \
                patch.object(vm.os, "cpu_count", return_value=4), patch("sys.stdin.isatty", return_value=True), \
                patch.object(vm, "confirm", return_value=False), \
                patch.object(vm, "password_prompt", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            vm.create(self.history.start("host", "create", self.history.records()[0]))
        self.assertEqual(self.history.records()[0]["stage"], "Awaiting credentials")

    def test_tab_requires_action_and_enter(self):
        token = "STOP 12345678-1234-1234-1234-123456789012"
        self.assertEqual(console_ui.complete_target("", token), "")
        self.assertEqual(console_ui.complete_target("ST", token), "ST")
        self.assertEqual(console_ui.complete_target("STOP 9", token), "STOP 9")
        keys = iter("STOP\t\b2\r")
        self.assertEqual(console_ui.windows_confirmation(token, lambda: next(keys), lambda s: None), token)
        with self.assertRaises(StopIteration):
            console_ui.windows_confirmation(token, iter("STOP\t").__next__, lambda s: None)
