"""OpenSSH argument and transfer tests with no network."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import remote_host as remote


class RemoteHost(unittest.TestCase):
    def test_paths_and_host_validation(self):
        for value in ("a;id", "$(id)", "a/../b", "-bad", "a b", "a\nb", "~user", ""):
            with self.assertRaises(ValueError):
                remote.path_arg(value)
        with patch.object(remote.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                remote.ssh("-bad", "hostname")
            run.assert_not_called()

    def test_transfer_cancelled(self):
        with patch("builtins.input", return_value=""), patch.object(remote, "copy") as copy, \
             patch.object(remote, "ssh") as ssh:
            remote.stage("demo")
            remote.launch("demo")
            copy.assert_not_called()
            ssh.assert_not_called()

    def test_launch_exact_target_and_strict_keys(self):
        with remote.hints.session(), patch("builtins.input", side_effect=["/srv/ops", "RUN demo"]), \
             patch.object(remote.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            remote.launch("demo")
            args = run.call_args.args[0]
            self.assertIn("-tt", args)
            self.assertIn("-oStrictHostKeyChecking=yes", args)
            self.assertEqual(args[-2], "demo")
            self.assertIn("cd /srv/ops", args[-1])
            self.assertNotIn("sudo", args[-1])
            self.assertEqual(remote.hints.get("demo", "path"), "/srv/ops")
            self.assertFalse(remote.hints.get("other", "path"))

    def test_runtime_bundle(self):
        def inspect(folder, target, tree):
            self.assertTrue(tree)
            self.assertEqual(target, "demo:vbox-transfer.0123456789/")
            self.assertTrue((Path(folder)/"scripts"/"workflow.py").is_file())
            self.assertTrue((Path(folder)/"assets"/"templates"/"console.bash.in").is_file())
            self.assertFalse(any(f.suffix in (".log", ".json", ".vdi", ".vbox") for f in Path(folder).rglob("*")))
        with remote.hints.session(), patch("builtins.input", return_value="UPLOAD demo"), \
             patch.object(remote, "ssh", return_value="vbox-transfer.0123456789"), \
             patch.object(remote, "copy", side_effect=inspect):
            remote.stage("demo")
            self.assertTrue(remote.hints.get("demo", "path").endswith("virtualbox-operations"))

    def test_download_private_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp)/"report.html"
            existing.write_text("old")
            def fetch(source, dest):
                self.assertEqual(source, "demo:/tmp/report.html")
                Path(dest).write_text("new")
            with patch("builtins.input", side_effect=["/tmp/report.html", tmp, "FETCH demo"]), \
                 patch.object(remote, "copy", side_effect=fetch):
                remote.download("demo")
            self.assertEqual(existing.read_text(), "old")
            self.assertEqual(next(Path(tmp).glob("vbox-download-*/report.html")).read_text(), "new")

    def test_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/"notes.txt"
            source.write_text("test")
            with patch("builtins.input", side_effect=[str(source), "SEND demo"]), \
                 patch.object(remote, "ssh", return_value="vbox-transfer.0123456789"), \
                 patch.object(remote, "copy") as copy:
                remote.upload("demo")
                copy.assert_called_once_with(str(source), "demo:vbox-transfer.0123456789/notes.txt")
