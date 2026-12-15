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
