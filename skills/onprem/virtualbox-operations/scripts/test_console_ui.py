"""Terminal output contracts, tested without touching VirtualBox."""
from contextlib import ExitStack
import hashlib
import io
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import console_ui as ui


class Terminal(io.StringIO):
    encoding = "utf-8"

    def isatty(self):
        return True


class Console(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(os.environ, {"TERM": "xterm", "NO_COLOR": "", "VBOX_ASCII": "",
                                                    "VBOX_PLAIN": "", "VBOX_NO_SPINNER": ""}))
        stack.enter_context(patch.object(ui, "WINDOWS", False))
        self.out = Terminal()
        self.err = Terminal()
        stack.enter_context(patch.object(sys, "stdout", self.out))
        stack.enter_context(patch.object(sys, "stderr", self.err))

    def test_iso_progress_redraws_two_rows(self):
        with patch.object(ui.time, "monotonic", side_effect=[1, 2, 2.01]):
            update = ui.download_progress(4_000_000)
            update(0)
            update(2_000_000)
            update(4_000_000, final=True)
        display = self.out.getvalue()
        self.assertEqual(display.count("\033[2A"), 2)
        self.assertIn("50%", display)
        self.assertIn("2.0 / 4.0 MB downloaded", display)
        self.assertIn("100%", display)
        self.assertTrue(display.endswith("4.0 / 4.0 MB downloaded\n"))

    def test_iso_unknown_size(self):
        ui.download_progress(0)(1_000_000, final=True)
        self.assertIn("1.0 MB downloaded (total unknown)", self.out.getvalue())
        self.assertNotIn("%", self.out.getvalue())

    def test_iso_plain_summary(self):
        with patch.dict(os.environ, {"VBOX_PLAIN": "1"}):
            update = ui.download_progress(3_000_000)
            update(0)
            update(3_000_000, final=True)
        self.assertEqual(self.out.getvalue(), "3.0 / 3.0 MB downloaded\n")

    def test_launcher_and_role_choices_have_icons(self):
        import workflow
        self.assertEqual(set(workflow.ACTION_ICONS), set(workflow.LABELS))
        self.assertEqual(set(workflow.ROLE_ICONS), set(workflow.ROLES))
        with patch.object(sys, "argv", ["workflow"]), patch.object(workflow.os, "umask"), \
                patch.object(workflow.setup_tools, "refresh"), patch.object(workflow, "input", return_value="0"):
            workflow.main()
        for icon in [*workflow.ROLE_ICONS.values(), "🧰", "🌿", "🚪"]:
            self.assertIn(icon, self.out.getvalue())
        for role in workflow.ROLES:
            self.out.seek(0)
            self.out.truncate()
            with patch.object(workflow.job_history, "History"), patch.object(workflow, "State") as state, patch.object(workflow, "local"), \
                    patch.object(workflow, "advice", return_value=""), patch.object(workflow, "input", return_value="0"):
                state.return_value.read.return_value = dict(step="diagnose", status="pending", section="")
                workflow.run(role, home_menu=True)
            for action in workflow.menu(role):
                self.assertIn(workflow.ACTION_ICONS[action] + "  " + workflow.LABELS[action], self.out.getvalue())
            for icon in ("🔄", "🧰", "🌿", "🔙", "🚪"):
                self.assertIn(icon, self.out.getvalue())

    def test_generated_choices_and_logs(self):
        from backup_prompts import choose
        with patch("builtins.input", return_value="1"):
            self.assertEqual(choose("VM number", ["demo"]), 0)
        self.assertIn("🔹  demo", self.out.getvalue())
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp)/"report"
            ui.say(1, "Inspect", icon="🔍", file=ui.ReportStream(self.out, log))
            self.assertEqual(log.read_text(), "1 Inspect\n")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Debian power menu")
    def test_power_menu_all_actions_and_plain_output(self):
        from vm_power import power_menu
        power_menu()
        lines = self.out.getvalue().splitlines()
        self.assertEqual(len(lines), 8)
        for line, key, icon in zip(lines, "12345670", "🛑 🔄 🔧 🟢 🚨 ⚠️ ❌ 🔙".split()):
            self.assertIn(key + "\033[0m  " + icon + "  ", line)
        for mode in ("VBOX_PLAIN", "VBOX_ASCII"):
            self.out.seek(0)
            self.out.truncate()
            with patch.dict(os.environ, {mode: "1"}):
                power_menu()
            self.assertTrue(self.out.getvalue().isascii())
            if mode == "VBOX_PLAIN":
                self.assertNotIn("\033", self.out.getvalue())
                self.assertIn("0 Cancel", self.out.getvalue())

    def test_status_text_and_key(self):
        ui.say("Verified", "guest")
        ui.say("Stopped. Check console.", file=self.err)
        ui.say(17, "Session audit")
        self.assertIn("✅  Verified guest", self.out.getvalue())
        self.assertIn("\033[1;36m17", self.out.getvalue())
        self.assertIn("\033[1;31m❌  Stopped.", self.err.getvalue())

    def test_no_escape_in_pipes_or_logs(self):
        stream = io.StringIO()
        ui.say("Verified", "guest", file=stream)
        self.assertEqual(stream.getvalue(), "Verified guest\n")
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp)/"report"
            ui.say("Verified", "guest", file=ui.ReportStream(self.out, log))
            self.assertEqual(log.read_text(), "Verified guest\n")
            self.assertIn("✅", self.out.getvalue())

    def test_opt_out(self):
        for key, value in (("NO_COLOR", "1"), ("VBOX_PLAIN", "1"), ("TERM", "dumb")):
            with patch.dict(os.environ, {key: value}), patch.object(ui.threading, "Thread") as worker:
                with ui.activity("No motion"):
                    self.assertEqual(ui.styled("Verified", self.out), "Verified")
                worker.assert_not_called()

    def test_ascii_and_static(self):
        with patch.dict(os.environ, {"VBOX_ASCII": "1", "VBOX_NO_SPINNER": "1"}):
            with patch.object(ui.threading, "Thread") as worker, ui.activity("Silent"):
                ui.stage(1, 3, "Installing")
                worker.assert_not_called()
            self.out.getvalue().encode("ascii")
            self.assertIn("1/3", self.out.getvalue())

    def test_confirmation_unchanged(self):
        with patch.object(sys, "stdin", Terminal()), patch("builtins.input", return_value="APPLY id") as read:
            self.assertEqual(ui.ask("Type APPLY id: "), "APPLY id")
            read.assert_called_once_with("")
            self.assertIn("Type APPLY id: ", self.out.getvalue())

    def test_narrow_bar_cleanup_after_interrupt(self):
        seen = threading.Event()
        write = self.err.write

        def capture(text):
            result = write(text)
            if "50%" in text:
                seen.set()
            return result

        with patch.object(self.err, "write", capture), patch.dict(os.environ, {"COLUMNS": "21"}):
            with self.assertRaises(KeyboardInterrupt), ui.activity("Backup checksum", lambda: (5, 10)):
                self.assertTrue(seen.wait(3))
                raise KeyboardInterrupt
        self.assertTrue(self.err.getvalue().endswith("\r\033[2K"))
        self.assertFalse(ui._active)
        self.assertNotIn("###", self.err.getvalue())

    def test_hash_bytes_unchanged(self):
        with tempfile.TemporaryFile() as stream:
            payload = b"test" * (1024*1024 + 2)
            stream.write(payload)
            stream.seek(0)
            digest = hashlib.sha256()
            for block in ui.hash_blocks(stream):
                digest.update(block)
            self.assertEqual(digest.digest(), hashlib.sha256(payload).digest())
