# SPDX-License-Identifier: GPL-3.0-only
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,Mock
import cli


class Provision(unittest.TestCase):
    def test_check_and_apply_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"approved"
            source.write_bytes(b"public fixture")
            digest=hashlib.sha256(source.read_bytes()).hexdigest()
            for approval,count in [("",2),("APPLY node",3)]:
                ui=Mock()
                ui.ask.side_effect=["node",digest,"CHECK",approval]
                with patch("cli.location",return_value=source),patch("subprocess.run",return_value=Mock(returncode=0)) as run:
                    cli.jenkins(ui)
                    self.assertEqual(run.call_count,count)
                    self.assertIn("--syntax-check",run.call_args_list[0].args[0])
                    self.assertIn("--check",run.call_args_list[1].args[0])
