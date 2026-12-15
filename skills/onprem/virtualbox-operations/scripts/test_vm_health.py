"""No real SSH, ping, guest changes or VirtualBox required."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import uuid

import health_probe as probe
import vm_health as health


class Health(unittest.TestCase):
    def setUp(self):
        self.uid = str(uuid.uuid4())
        self.login = ("user", "192.0.2.5")
        self.vm = dict(name="guest", macaddress1="080027000001", VMState="running", CfgFile=__file__)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.report = Path(tmp.name) / "sample.log"

    def test_cpu_and_memory(self):
        before = ([0]*8, 2)
        after = ([20, 0, 10, 60, 5, 0, 0, 5], 2)
        cpu = list(probe.rates("CPU", before, after, 1))
        self.assertIn(("CPU busy", "%", 35), cpu)
        self.assertIn(("I/O wait", "%", 5), cpu)
        mem = list(probe.rates("Memory", None, (2**21, 2**20, 0, 0), 1))
        self.assertIn(("RAM used", "%", 50), mem)
        self.assertIn(("Swap used", "GiB", 0), mem)

    def test_disk_intervals(self):
        usage = MagicMock(total=100, used=40, free=60)
        old = ({"sda": [0]*11}, usage)
        new = ({"sda": [4, 0, 4096, 20, 0, 0, 0, 0, 0, 500, 0]}, usage)
        rows = list(probe.rates("Disk", old, new, 2))
        self.assertIn(("sda read", "MiB/s", 1), rows)
        self.assertIn(("sda read", "IOPS", 2), rows)
        self.assertIn(("sda read await", "ms", 5), rows)
        self.assertIn(("sda busy", "%", 25), rows)
        self.assertFalse(any("write await" in row[0] for row in rows))

    def test_network_and_reset(self):
        old = {"eth0": [0]*16}
        new = {"eth0": [250000, 0, 1, 2, 0, 0, 0, 0, 500000, 0, 3, 4, 0, 0, 0, 0]}
        rows = list(probe.rates("Network", old, new, 2))
        self.assertIn(("eth0 TX", "Mbit/s", 2), rows)
        self.assertIn(("eth0 errors", "events/s", 2), rows)
        self.assertFalse(list(probe.rates("Network", new, old, 2)))

    def test_missing_counters_do_not_hide_memory(self):
        with patch.dict(probe.READERS, {"Network": lambda: {}, "Memory": lambda: (1024, 512, 0, 0)}), \
             patch.object(probe.time, "sleep"):
            result = probe.sample(["Memory", "Network"])
        self.assertEqual(result["errors"], ["Network"])
        self.assertEqual(result["rows"][0][3], [50]*5)

    def test_guest_identity(self):
        actual = uuid.UUID(bytes_le=uuid.UUID(self.uid).bytes)
        with patch.object(Path, "read_text", return_value=str(actual)):
            self.assertEqual(probe.identity(self.uid, []), "DMI UUID")
            with self.assertRaises(ValueError):
                probe.identity(str(uuid.uuid4()), [])
        with patch.object(Path, "read_text", side_effect=[PermissionError(), "08:00:27:00:00:01"]), \
             patch.object(Path, "glob", return_value=[Path("address")]):
            self.assertEqual(probe.identity(self.uid, ["080027000001"]), "NIC MAC")

    def test_all_and_focused_menu(self):
        for key, (_, _, groups) in health.MENU.items():
            with patch("builtins.input", return_value=key):
                self.assertEqual(health.selection(), groups)
        with patch("builtins.input", side_effect=["x", "0"]):
            self.assertEqual(health.selection(), ())

    def test_poweroff_blocks_connection(self):
        with patch.object(health, "selection", return_value=("CPU",)), patch.object(health, "endpoint") as ask:
            with self.assertRaisesRegex(ValueError, "option 17"):
                health.run(self.uid, dict(self.vm, VMState="poweroff"), self.report)
            ask.assert_not_called()

    def test_owner_registration_used(self):
        with patch.object(health.os, "geteuid", return_value=0), \
             patch.object(health.pwd, "getpwuid", return_value=MagicMock(pw_uid=1000, pw_name="owner")), \
             patch("vm_sessions.inventory", return_value="running") as inventory:
            self.assertEqual(health.owner_view(self.uid, dict(self.vm, VMState="poweroff")), "owner")
            inventory.assert_called_once()

    def test_individual_probe(self):
        response = dict(name="test", match="DMI UUID", rows=[["CPU", "CPU busy", "%", [20, 50]]], errors=[])
        with patch.object(health.subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 0, stdout=json.dumps(response).encode())) as run:
            health.collect(self.uid, self.vm, self.login, ("CPU",))
            args = run.call_args.args[0]
            self.assertEqual(args[-1], "CPU")
            self.assertIn("-oStrictHostKeyChecking=yes", args)
            self.assertNotIn("sudo", args)
            compile(run.call_args.kwargs["input"], "guest", "exec")
            run.return_value.returncode = 42
            with self.assertRaisesRegex(ValueError, "identity"):
                health.collect(self.uid, self.vm, self.login, ("CPU",))

    def test_latency_partial(self):
        conn = MagicMock()
        conn.__enter__.return_value.recv.return_value = b"SSH-2.0-fixture\r\n"
        with patch.object(health.socket, "create_connection", side_effect=[conn]*4+[TimeoutError()]), \
             patch.object(health.time, "sleep"), patch.object(health.shutil, "which", return_value=None):
            rows, notes = health.latency(self.login[1])
            self.assertEqual([len(row[3]) for row in rows], [4, 4])
            self.assertIn("4/5", notes[0])
            self.assertIn("skipped", notes[1])

    def test_ping(self):
        with patch.object(health.shutil, "which", return_value="ping"), \
             patch.object(health.subprocess, "run", return_value=MagicMock(stdout="time=1.23 ms\ntime=2 ms")):
            rows, _ = health.ping(self.login[1])
            self.assertEqual(rows[0][3], [1.23, 2])

    def test_full_report(self):
        sample = dict(rows=[["CPU", "CPU busy", "%", [20, 40]]], errors=[])
        with patch("builtins.input", side_effect=["1", "user@192.0.2.5"]), \
             patch.object(health.shutil, "which", return_value="ssh"), \
             patch.object(health.hints, "discover", return_value=""), \
             patch.object(health, "collect", return_value=("test", "NIC MAC", list(sample["rows"]), [])), \
             patch.object(probe, "sample", return_value=sample), \
             patch.object(health, "latency", return_value=([("Latency", "TCP", "ms", [4])], [])):
            health.run(self.uid, dict(self.vm, name="<script>bad</script>"), self.report)
        path = self.report.with_suffix(".health.html")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        page = path.read_text()
        for marker in ("Host CPU", "Guest CPU", "Latency", "30.00", "<svg", "&lt;script&gt;"):
            self.assertIn(marker, page)
        self.assertNotIn("<script>", page)
