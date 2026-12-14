import os
import select
import subprocess
import sys
import unittest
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

    def test_terminal(self):
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        script = ('import backup_prompts as p; p.enable_editing(); '
                  'print("accepted", p.confirm("Restart? ", "START"))')
        with subprocess.Popen([sys.executable, "-B", "-c", script], cwd=Path(__file__).parent,
                              stdin=slave, stdout=slave, stderr=slave,
                              env=dict(os.environ, TERM="xterm", INPUTRC="/dev/null")) as child:
            try:
                output = b""
                while b"Restart? " not in output:
                    self.assertTrue(select.select([master], [], [], 3)[0])
                    output += os.read(master, 4096)
                os.write(master, b"STAAA\x7f\x7fRT\x1b[D\x1b[C\r")
                self.assertEqual(child.wait(timeout=3), 0)
                self.assertIn(b"accepted True", os.read(master, 4096))
            finally:
                if child.poll() is None:
                    child.kill()
