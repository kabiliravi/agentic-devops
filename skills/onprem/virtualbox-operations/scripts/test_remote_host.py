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


class RemoteHealth(unittest.TestCase):
    def setUp(self):
        self.path = "vbox-transfer.0123456789/health_probe.py"

    def test_guest_and_host_route_to_separate_menus(self):
        with remote.hints.session(), patch.object(remote, "ssh", return_value="server\nuser\n"), \
                patch.object(remote.shutil, "which", return_value="ssh"), \
                patch.object(remote, "health_run") as run:
            # Enter accepts a default target. Explicitly return from target selection.
            with self.assertRaises(remote.nav.Jump):
                with patch("builtins.input", side_effect=["guest-alias", "1", "B", "M"]):
                    remote.panel("guest")
            with patch("builtins.input", side_effect=["hypervisor", "6", "1", "0", "0"]):
                remote.panel("host")
            self.assertEqual([c.args[:2] for c in run.call_args_list],
                             [("guest-alias", "guest"), ("hypervisor", "host")])
            self.assertEqual(remote.hints.get("client", "client"), "guest-alias")
            self.assertEqual(remote.hints.get("client", "remote"), "hypervisor")

    def test_upload_only_and_separate_run_approval(self):
        with remote.hints.session(), patch.object(remote, "ssh") as ssh, \
             patch.object(remote, "new_folder", return_value="vbox-transfer.0123456789"), \
             patch.object(remote.shutil, "which", return_value="scp"), patch.object(remote, "copy") as copy, \
             patch("builtins.input", side_effect=["2", "UPLOAD demo", "", "0"]):
            remote.health_menu("demo", "guest", "server", "user")
            copy.assert_called_once_with(str(remote.PROBE), "demo:" + self.path)
            ssh.assert_not_called()
            self.assertEqual(remote.hints.get(("guest", "demo"), "health_path"), self.path)
            self.assertFalse(remote.hints.get(("host", "demo"), "health_path"))

    def test_reject_wrong_path_and_wrong_target(self):
        with patch.object(remote, "ssh", return_value='{"role":"host","name":"other","login":"user"}') as ssh, \
             patch.object(remote, "approve", return_value=True):
            with self.assertRaises(ValueError):
                remote.health_run("demo", "guest", "server", "user", "../bad.py")
            ssh.assert_not_called()
            with self.assertRaisesRegex(ValueError, "changed target"):
                remote.health_run("demo", "guest", "server", "user")

    def test_both_transports(self):
        import json
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, "home", return_value=Path(tmp)), \
             patch.object(remote, "approve", return_value=True), patch.object(remote, "ssh") as ssh:
            for role, path in (("guest", None), ("host", self.path)):
                ssh.return_value = json.dumps(dict(role=role, name="server", login="user", registered=2,
                                                  running=1, rows=[["CPU", "CPU busy", "%", [15, 20]]], errors=[]))
                remote.health_run("demo", role, "server", "user", path)
                command = ssh.call_args.args[1]
                self.assertNotIn("sudo", command)
                if path:
                    self.assertIn("sha256sum --check", command)
                    self.assertIsNone(ssh.call_args.kwargs["payload"])
                else:
                    self.assertIn("python3 -I -B - guest", command)
                    self.assertEqual(ssh.call_args.kwargs["payload"], remote.PROBE.read_text())
                report = next(Path(tmp).glob("vbox-health-*/" + role + ".health.html")).read_text()
                self.assertIn(role.title() + " CPU", report)
                self.assertIn("17.50", report)

    def test_shell_executes_matching_copy_and_blocks_changed_copy(self):
        import os
        import shutil
        if os.name != "posix" or not all(shutil.which(c) for c in ("hostname", "id", "sha256sum", "python3")):
            self.skipTest("Requires Linux shell utilities")
        machine = subprocess.check_output(["hostname"], text=True).strip()
        login = subprocess.check_output(["id", "-un"], text=True).strip()
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, "home", return_value=Path(tmp)), \
             patch.object(remote, "approve", return_value=True):
            script = Path(tmp) / self.path
            script.parent.mkdir()
            fixture = Path(tmp) / "fixture.py"
            fixture.write_text("import json,sys\nprint(json.dumps(dict(role=sys.argv[1],"
                               f"name={machine!r},login={login!r},"
                               "rows=[['CPU','CPU busy','%',[10]]],errors=[])))")
            shutil.copyfile(fixture, script)

            def shell(target, command, payload):
                return subprocess.run(["/bin/sh", "-c", command], cwd=tmp, env=dict(os.environ, HOME=tmp),
                                      text=True, input=payload, capture_output=True, check=True).stdout

            with patch.object(remote, "PROBE", fixture), patch.object(remote, "ssh", side_effect=shell):
                for path in (None, self.path):
                    remote.health_run("demo", "guest", machine, login, path)
                script.write_text("open('unexpected', 'w').close()")
                with self.assertRaises(subprocess.CalledProcessError):
                    remote.health_run("demo", "guest", machine, login, self.path)
                self.assertFalse((Path(tmp) / "unexpected").exists())

    def test_linux_probe_inventories_only_on_host(self):
        import health_probe as probe
        if not probe.sys.platform.startswith("linux"):
            self.skipTest("Linux counters")
        with patch.object(probe, "sample", side_effect=lambda groups: dict(rows=[], errors=[])), \
             patch.object(probe.socket, "create_connection", side_effect=OSError), \
             patch.object(probe.subprocess, "check_output", side_effect=['"one" {a}\n"two" {b}\n',
                                                                        '"one" {a}\n', OSError]) as inventory:
            self.assertIn("Latency", probe.local_health("guest")["errors"])
            inventory.assert_not_called()
            host = probe.local_health("host")
            self.assertEqual((host["registered"], host["running"]), (2, 1))
            self.assertIn("VirtualBox", probe.local_health("host")["errors"])
