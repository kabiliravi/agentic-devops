import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import workflow as w
from checkpoint import State


class Workflow(unittest.TestCase):
    def test_child_navigation_and_paused_checkpoint(self):
        for code in (w.nav.MAIN, w.nav.PARENT):
            with tempfile.TemporaryDirectory() as tmp, patch.object(w, "local", return_value={"Findings": []}), \
                    patch.object(w, "prerequisites", return_value=True), patch.object(w, "execute", return_value=code) as act, \
                    patch.object(w, "input", side_effect=["2", "0"]):
                state = State("host", w.menu("host"), Path(tmp))
                with patch.object(w, "State", return_value=state):
                    self.assertEqual(w.run("host"), code == w.nav.MAIN)
                self.assertEqual(state.read()["status"], "paused")
                self.assertEqual(state.read()["step"], "inspect")
                act.assert_called_once()

    def test_return_to_last_role_without_action(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, "home", return_value=Path(tmp)), \
                patch("tempfile.tempdir", str(Path(tmp).resolve())), \
                patch.object(w.sys, "argv", ["launcher"]), patch.object(w.os, "umask"), \
                patch.object(w.setup_tools, "refresh"), patch.object(w, "input", side_effect=["1", "r", "0"]), \
                patch.object(w, "run", return_value=True) as run:
            w.main()
        self.assertEqual([c.args for c in run.call_args_list], [("host",), ("host",)])

    def test_role_separation(self):
        with patch("workflow.on_debian", return_value=False):
            for role in ("guest", "client"):
                self.assertFalse(set(w.menu(role)) & set(w.HOST))
            self.assertNotIn("kvm", w.menu("host"))
            self.assertIn("health", w.menu("client"))
            self.assertIn("retire", w.menu("host"))

    def test_resume_and_corruption(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            state = State("client", w.menu("client"), base)
            self.assertIsNone(state.read())
            state.save("health", "pending", "Website")
            self.assertEqual(State("client", w.menu("client"), base).read()["section"], "Website")
            self.assertIsNone(State("host", w.menu("host"), base).read())
            blob = json.loads(state.path.read_text())
            blob["state"]["step"] = "full"
            for content in (json.dumps(blob), "broken", "[]", "x"*5000):
                state.path.write_text(content)
                self.assertIsNone(state.read())

    def test_interrupt_never_replays(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = State("host", w.menu("host"), Path(tmp))
            state.save("retire", "pending")
            with patch("workflow.State", return_value=state), patch("workflow.local", return_value={}), \
                    patch("workflow.execute") as execute, patch("builtins.input", return_value="0"):
                w.run("host")
                execute.assert_not_called()

    @patch("workflow.setup_tools.locate", return_value="ssh")
    @patch("workflow.subprocess.run")
    def test_remote(self, run, locate):
        run.return_value = subprocess.CompletedProcess([], 0, b'{"Role":"host","Findings":[]}')
        with patch("builtins.input", side_effect=["host-alias", "py -3"]):
            self.assertTrue(w.remote("host"))
        self.assertEqual(run.call_args.args[0][-1], "py -3 -B - host")
        self.assertIn("-oStrictHostKeyChecking=yes", run.call_args.args[0])
        with patch("builtins.input", side_effect=["host", "python; echo"]):
            with self.assertRaises(ValueError):
                w.remote("host")
        self.assertEqual(run.call_count, 1)

    def test_resume_does_not_count_unchecked(self):
        with patch("builtins.input", side_effect=["CHECK", "RESUME", "https://test.invalid", "ok", ""]), \
                patch("application_health.check", return_value=True) as check:
            self.assertEqual(w.health.main(resume="Application"), 2)
            self.assertEqual(check.call_count, 1)


class InspectResources(unittest.TestCase):
    def test_inspected_uuid_is_preserved(self):
        uid = "42f0916a-23b7-4a51-9691-9580b61b27ba"
        with patch.object(w.vm, "pick", return_value=(uid, {})), \
                patch.object(w, "menu", return_value=["inspect", "resources"]), \
                patch.object(w, "prerequisites", return_value=True) as checks, \
                patch.object(w, "debian", return_value=0) as launch, \
                patch("builtins.input", side_effect=["", "CHANGE"]), \
                patch.object(w.State, "save") as save:
            state = object.__new__(w.State)
            w.execute("host", "inspect", state)
            launch.assert_not_called()
            w.execute("host", "inspect", state)
            checks.assert_called_once_with("resources")
            save.assert_called_once_with("resources", "pending", "")
            launch.assert_called_once_with("resources", uid)

    def test_debian_power_requires_configuration_owner(self):
        with patch.object(w, "on_debian", return_value=True), \
                patch.object(w.os, "geteuid", create=True, return_value=-1), \
                patch.object(w.vm, "pick", return_value=("vm", {"CfgFile": __file__})), \
                patch.object(w.hints, "confirm_host"), patch.object(w.vm, "power") as power:
            for operation in ("start", "stop"):
                with self.assertRaisesRegex(ValueError, "settings owner"):
                    w.execute("host", operation, None)
            power.assert_not_called()
