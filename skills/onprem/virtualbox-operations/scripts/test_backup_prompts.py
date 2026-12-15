import os
import select
import subprocess
import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import backup_prompts as prompts


class PromptTests(unittest.TestCase):
    def test_retry(self):
        with patch("builtins.input", side_effect=["login", "host", "vm", "0", "2", "1"]):
            self.assertTrue(prompts.confirm("Host", "host"))
            self.assertEqual(prompts.choose("VM", ["guest"]), 0)

    def test_no_implicit_approval(self):
        with patch("builtins.input", side_effect=["start", "START ", ""]):
            self.assertFalse(prompts.confirm("Restart", "START"))

    def test_diagnostic_report_editing(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "session.log"
            script = ('import sys, pathlib; from console_ui import ask, ReportStream; '
                      f'sys.stdout = ReportStream(sys.stdout, pathlib.Path({str(report)!r})); '
                      'user = ask("Guest SSH username: "); '
                      'sys.exit(0 if user == "nkabiliravi" else 1)')
            for plain in ("", "1"):
                with self.subTest(plain=plain):
                    self.run_terminal(script, b"Guest SSH username: ",
                                      b"wrong\x15nkabXX\x08\x7filirvi\x1b[D\x1b[D"
                                      b"a\x1b[CX\x1b[D\x1b[3~\r", plain)
            self.assertNotIn("nkabiliravi", report.read_text())

    def test_terminal(self):
        script = ('import backup_prompts as p; p.enable_editing(); '
                  'print("accepted", p.confirm("Restart? ", "START"))')
        output = self.run_terminal(script, b"Restart? ", b"STAAA\x7f\x7fRT\x1b[D\x1b[C\r")
        self.assertIn(b"accepted True", output)

    def run_terminal(self, script, prompt, keys, plain=""):
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        with subprocess.Popen([sys.executable, "-B", "-c", script], cwd=Path(__file__).parent,
                              stdin=slave, stdout=slave, stderr=slave,
                              env=dict(os.environ, TERM="xterm", VBOX_PLAIN=plain, NO_COLOR="", INPUTRC="/dev/null")) as child:
            try:
                output = b""
                while prompt not in output:
                    self.assertTrue(select.select([master], [], [], 3)[0])
                    output += os.read(master, 4096)
                os.write(master, keys)
                self.assertEqual(child.wait(timeout=3), 0)
                return os.read(master, 4096) if select.select([master], [], [], 1)[0] else b""
            finally:
                if child.poll() is None:
                    child.kill()
