# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

import logbook
from runtime import ui as viewer
from controller import Controller, Problem
import menus
import probe
import requirements_check as check
import terminal as ui
import workflow


class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.output = io.StringIO()
        self.enterContext(redirect_stdout(self.output))
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(logbook, "root", None))
        self.enterContext(patch.object(logbook, "current", None))
        logbook.start(self.folder)
        self.addCleanup(ui.reset)
        ui.reset()

    def test_home_reuses_hostname_without_port(self):
        last = dict(url='http://jenkins.example:8080/path',action='B',stage='draft')
        with patch.object(workflow,'session',Mock(last=last)), \
                patch.object(workflow,'menu',side_effect=['D','J','Y','0']), \
                patch.object(workflow,'open_setup') as launch:
            workflow.home()
        self.assertEqual([call.args for call in launch.call_args_list],
                         [(name,'jenkins.example') for name in ('docker-setup','java','python')])

    def test_return_to_plain_menu_after_child_failure(self):
        import runtime
        with patch.object(runtime.ui,'open_setup',side_effect=OSError), \
                patch.object(ui,'detect',return_value=False), \
                patch.object(ui,'LIVE',True), patch.object(ui,'COLOR',True), patch.object(ui,'ICONS',True):
            with self.assertRaises(OSError):
                runtime.open_setup('docker-setup')
            with patch('builtins.input',return_value='X'), self.assertRaises(menus.ExitCLI):
                menus.menu('JENKINS',{'D':'Docker setup'},level='home')
            self.assertNotIn('\033',self.output.getvalue())

    def test_docker_missing_handoff(self):
        report = check.Report()
        check.console(report, "script.sh.copy: 1: docker: not found")
        self.assertIn("docker", report.tools)
        self.assertNotIn("docker-workflow", report.plugins)
        menu = Mock(side_effect=["D", "0"])
        with patch.object(check, "inspect", return_value=report), \
                patch.object(check, "inventory", return_value=(set(), set(), {})), \
                patch("platform.node", return_value="lab"), \
                patch("subprocess.run", return_value=Mock(returncode=0)) as launch:
            self.assertFalse(check.review(Mock(parts=Mock(hostname="lab")), "", menu, standalone=True))
        self.assertEqual(launch.call_args.kwargs["env"]["SKILL_JENKINS_HOST"], "lab")
        self.assertIn("D", menu.call_args.args[1])
        launch.assert_called_once()
        self.assertEqual(Path(launch.call_args.args[0][-1]).parts[-3:],
                         ("docker-setup", "scripts", "cli.py"))

    def test_scan(self):
        (self.folder / "Jenkinsfile").write_text("""
        // slackSend(message: 'not required')
        pipeline { agent any
          stages { stage('Compile') { steps {
            withCredentials([string(credentialsId: 'private-value')]) {
              sh 'bash ci.sh'
              sh(script: 'docker build . && kubectl version')
              junit 'results.xml'
            }
          }}}
        }""")
        (self.folder / "ci.sh").write_bytes(b"mvn package\r\n./missing.sh\r\n")
        r = check.Report()
        check.local_scan(r, "Jenkinsfile", self.folder)
        self.assertTrue({"pipeline-model-definition", "credentials-binding",
                         "workflow-durable-task-step", "junit"} <= r.plugins)
        self.assertNotIn("slack", r.plugins)
        self.assertTrue({"bash", "mvn", "docker", "kubectl"} <= r.tools)
        self.assertTrue(any("missing.sh" in v for v in r.notes))
        self.assertTrue(any("CRLF" in v for v in r.notes))

    def test_workspace(self):
        c = Mock()
        c.request.side_effect = [(200, {}, b"pipeline { stages { stage('a'){ steps { sh './ci.sh' } } } }"),
                                 (200, {}, b"kubectl version")]
        r = check.Report()
        check.workspace_scan(c, "job/demo/", "ci.Jenkinsfile", r)
        self.assertIn("kubectl", r.tools)
        self.assertEqual(c.request.call_args.args[0], "job/demo/ws/ci.sh")
        check.workspace_scan(c, "job/demo/", "../Jenkinsfile", r)
        self.assertEqual(c.request.call_count, 2)

    def test_console_and_privacy(self):
        r = check.Report()
        check.console(r, "private-value\n[Pipeline] sh\nNo such DSL method 'readJSON'\n"
                         "sh: mvn: not found\nCLI_TOOL git FOUND\nFinished: FAILURE")
        self.assertIn("pipeline-utility-steps", r.plugins)
        self.assertIn("mvn", r.tools)
        data = logbook.current.read_text()
        self.assertNotIn("private-value", data)
        self.assertIn("git FOUND", data)
        self.assertIn("FAILURE", data)

    def test_recheck_and_install_one(self):
        c = Mock(auth=True, url="https://ci.example.org", http_opt_in=False)
        plugin = {"shortName": "workflow-job", "active": True,
                  "dependencies": [{"shortName": "credentials", "optional": False},
                                   {"shortName": "git", "optional": True}]}
        c.read.side_effect = [{"plugins": [plugin]}, {"plugins": [plugin, {"shortName": "credentials",
                              "active": True}, {"shortName": "workflow-cps", "active": False}]}]
        c.request.return_value = (302, {"Location": "/pluginManager/updates/"}, b"")
        with patch("builtins.input", side_effect=["P", "credentials", "INSTALL credentials", ":back"]):
            check.review(c, "job/demo/", workflow.menu, xml=b"<flow-definition/>", standalone=True)
        self.assertEqual(c.read.call_count, 2)
        c.request.assert_called_once()
        self.assertEqual(c.request.call_args.args[0], "pluginManager/installNecessaryPlugins")
        nodes = ET.fromstring(c.request.call_args.kwargs["body"]).findall("install")
        self.assertEqual([x.get("plugin") for x in nodes], ["credentials@0"])
        self.assertIn("INACTIVE workflow-cps", self.output.getvalue())

    def test_partial_scan_shows_install_controls_and_checks_manual_id(self):
        c = Mock(auth=True, url="https://ci.example.org", http_opt_in=False)
        active = [{"shortName": name, "active": True} for name in ("workflow-cps", "workflow-job")]
        c.read.side_effect = [{"plugins": active}, {"plugins": active},
                              {"plugins": active + [{"shortName": "pipeline-utility-steps", "active": True}]}]
        c.request.return_value = (302, {"Location": "/pluginManager/updates/"}, b"")
        with patch("builtins.input", side_effect=["I", "P", "?", "readJSON,workflow-job",
                                                "INSTALL pipeline-utility-steps", ":back"]):
            check.review(c, "job/demo/", workflow.menu, xml=b"<flow-definition/>", standalone=True)
        output = self.output.getvalue()
        self.assertIn("Install all suggested missing plugins (0)", output)
        self.assertIn("None detected in available evidence", output)
        self.assertIn("Verified active: pipeline-utility-steps", output)
        c.request.assert_called_once()
        self.assertEqual([n.get("plugin") for n in ET.fromstring(c.request.call_args.kwargs["body"])],
                         ["pipeline-utility-steps@0"])

    def test_compiler_diagnostics(self):
        report = check.Report()
        check.console(report, 'WorkflowScript: 17: Invalid agent type "docker" specified. private-fixture')
        self.assertIn("docker-workflow", report.plugins)
        self.assertIn("Compilation error at Jenkinsfile line 17", report.notes)
        self.assertNotIn("private-fixture", str(report.notes))

    def test_docker_agent_inventory_guidance(self):
        for state, hint in [(None, "Use P and enter docker-workflow"),
                            (False, "installed but inactive"), (True, "Declarative (pipeline-model-definition)")]:
            with self.subTest(active=state):
                report = check.Report()
                check.console(report, 'Checking out Revision abc\nWorkflowScript: 3: Invalid agent type "docker" '
                              'specified. Must be one of [any, label, none] @ line 3, column 9.')
                self.assertIn("docker", report.tools)
                self.assertIn("pipeline-model-definition", report.plugins)
                c = Mock()
                plugins = [{"shortName": "pipeline-model-definition", "active": True}]
                if state is not None:
                    plugins.append({"shortName": "docker-workflow", "active": state})
                c.read.return_value = {"plugins": plugins}
                start = self.output.tell()
                missing, inactive, _ = check.inventory(c, report)
                self.assertEqual("docker-workflow" in missing, state is None)
                self.assertEqual("docker-workflow" in inactive, state is False)
                self.assertIn(hint, self.output.getvalue()[start:])
                c.request.assert_not_called()

    def test_docker_agent_source(self):
        for agent in ["docker { image 'example' }", "dockerfile true", "dockerfile { dir 'build' }"]:
            report = check.Report()
            check.scan(report, "pipeline { agent { " + agent + " } }")
            self.assertIn("docker-workflow", report.plugins)
            self.assertIn("docker", report.tools)

    def test_no_install_without_inventory(self):
        c = Mock()
        c.read.side_effect = Problem("denied")
        with patch("builtins.input", side_effect=["P", "I", ":back"]):
            check.review(c, "", menus.menu, xml=b"<flow-definition/>", standalone=True)
        self.assertIn("Installation blocked", self.output.getvalue())
        c.request.assert_not_called()

    def test_cancel_and_bulk(self):
        c = Mock(auth=True, url="https://ci.example.org")
        c.request.return_value = (200, {}, b"")
        with patch("builtins.input", side_effect=["", "INSTALL git,slack"]):
            self.assertFalse(check.install_plugins(c, {"git"}))
            c.request.assert_not_called()
            self.assertTrue(check.install_plugins(c, {"git", "slack"}))
        self.assertEqual(len(ET.fromstring(c.request.call_args.kwargs["body"])), 2)
        with self.assertRaises(Problem):
            check.install_plugins(c, {"untrusted"})

    def test_probe_allowlist(self):
        text = probe.script_for("test-agent", {"mvn", "git"})
        self.assertIn("command -v mvn", text)
        self.assertIn("where.exe git", text)
        self.assertNotIn("checkout", text)
        for label, tools in [("label';", {"git"}), ("agent", {"git; bad"}), ("agent", set())]:
            with self.assertRaises(Problem):
                probe.script_for(label, tools)

    def test_unknown_inventory(self):
        c = Mock()
        c.read.side_effect = Problem("denied")
        with patch("builtins.input", return_value=":back"):
            self.assertFalse(check.review(c, "", menus.menu, xml=b"<flow-definition/>"))
        self.assertIn("UNKNOWN", self.output.getvalue())
        c.request.assert_not_called()

    def test_search_navigation_read_only(self):
        lines = ["Check Plugin", "PLUGIN", "unrelated"]
        self.assertEqual(len(viewer.search(lines, "plug", False, False)), 2)
        self.assertFalse(viewer.search(lines, "plug", True, False))
        self.assertEqual(len(viewer.search(lines, "^PL.G", True, True)), 1)
        with self.assertRaises(ValueError):
            viewer.search(lines, "[", True, True)
        other = self.folder / "other.log"
        other.write_text("untouched")
        self.assertNotIn(other, logbook.files())
        logbook.event("TEST", "sample")
        paths = logbook.files()
        with patch.object(viewer, "key", side_effect=["F10", "ESC", "down", "pgdn", "pgup", "right", "left", "tab",
                                                 "d", "n", "d", "y", "q"]), patch.object(ui, "LIVE", True):
            logbook.view()
        self.assertEqual(logbook.files(), paths)
        self.assertTrue(other.is_file())
        self.assertIn("READ ONLY", self.output.getvalue())

    def test_viewer_returns_to_partial_prompt(self):
        with patch.object(ui, "LIVE", True), patch.object(self.output, "isatty", return_value=True), \
                patch.object(ui, "key", side_effect=["a", "\x07", "b", "enter"]), patch("logbook.view") as view:
            self.assertEqual(ui.ask("Job: "), "ab")
            view.assert_called_once()

    def test_no_credentials_in_events(self):
        c = Controller("https://example.org")
        c.auth = "private-value"
        with patch("http.client.HTTPSConnection") as transport:
            response = transport.return_value.getresponse.return_value
            response.status = 403
            c.request("private-value", {"secret": "private-value"}, body=b"private-value")
        text = logbook.current.read_text()
        self.assertIn("POST 403", text)
        self.assertNotIn("private-value", text)

    def test_go_back_from_number_and_change_job(self):
        c = Controller("https://example.org")
        with patch.object(c, "read", return_value={}) as read, patch(
                "builtins.input", side_effect=["I", "before", ":back", "after", "7", ":back"]):
            workflow.operate(c)
        self.assertEqual(read.call_args.args[0], "job/after/7/")

    def test_jump_to_api(self):
        c = Controller("https://example.org")
        with patch("builtins.input", side_effect=[":api", ":jobs", ":back"]):
            workflow.operate(c)
        self.assertIn("REST API", self.output.getvalue())

    def test_colors_and_cursor(self):
        with patch.object(ui, "COLOR", True):
            with patch.object(viewer, "COLOR", True):
                line = viewer.highlight("hello", [(1, 3)], 0, 5, False)
            self.assertIn("\033[1;30;43mel", line)
            self.assertIn("\033[30;46mh", line)

    def test_job_preflight_blocks_build_on_back(self):
        c = Mock(auth=True, url="https://example.org")
        c.health.return_value = {}
        c.read.side_effect = [{"name": "demo", "buildable": True},
                              {"number": 1, "result": "FAILURE"},
                              {"plugins": [{"shortName": "workflow-job", "active": True}]}]
        c.request.side_effect = [(200, {}, b"<flow-definition/>"),
                                 (200, {}, b"No such DSL method 'readJSON'")]
        with patch("builtins.input", side_effect=["J", ":back"]):
            workflow.change(c, "Build", "demo", "job/demo/", check=True)
        self.assertIn("No new build submitted", self.output.getvalue())
        self.assertTrue(all(len(call.args) == 1 for call in c.request.call_args_list))
        self.assertIn("pipeline-utility-steps", self.output.getvalue())
        self.assertIn("Build #1 FAILURE", self.output.getvalue())

    def test_common_controls_last(self):
        for level in ("home", "login", "controller", "connected"):
            with self.subTest(level=level):
                self.output.seek(0)
                self.output.truncate()
                with patch("builtins.input", side_effect=["Z", "X"]), patch("logbook.view") as view:
                    with self.assertRaises(menus.ExitCLI):
                        menus.menu("Test", {"0": "Back", "F": "Forget defaults"}, level=level)
                    view.assert_called_once()
                output = self.output.getvalue()
                self.assertLess(output.index("Forget defaults"), output.index("Open log viewer"))
                self.assertTrue(output.rstrip().endswith("Exit CLI"))
                if level != "home":
                    self.assertLess(output.index("Open log viewer"), output.index("[Esc]"))

    def test_aligned_rows(self):
        self.output.seek(0)
        self.output.truncate()
        rows = [("R", "Resume last session", "\U0001f504", "32"),
                ("Ctrl+R", "REST API", "\u21a9", "35"), None,
                ("Z / Ctrl+G", "Open log viewer", "\U0001f4dc", "36")]
        with patch.object(ui, "COLOR", False), patch.object(ui, "ICONS", False):
            menus.render_rows(rows, 32)
        lines = self.output.getvalue().splitlines()
        self.assertEqual(lines[0].index("Resume"), lines[2].index("REST"))
        self.assertEqual(lines[0].index("Resume"), lines[1].index("session"))
        self.assertEqual(lines[0].index("Resume"), lines[4].index("Open"))
        self.output.seek(0)
        self.output.truncate()
        with patch.object(ui, "LIVE", True), patch.object(ui, "ICONS", True), \
                patch.object(self.output, "isatty", return_value=True), patch.object(ui, "COLOR", False):
            menus.render_rows(rows, 80)
        self.assertEqual(self.output.getvalue().count("\033[7G["), 3)

    def test_exit_from_connected_submenu(self):
        with patch("builtins.input", side_effect=["A", "X"]), self.assertRaises(menus.ExitCLI):
            workflow.operate(Controller("https://example.org"))

    def test_letter_keys(self):
        for title, keys in [("REST API", "123450"), ("Guided requests", "123456780"),
                            ("controller", "1234567JBGCDAEHLTPVQZ0"), ("Request body", "1234560"),
                            ("JENKINS", "123RFZ0"), ("Git checkout authentication", "1234G0")]:
            aliases = list(menus.letters(title, dict.fromkeys(keys)).values())
            self.assertTrue(all(k.isalpha() for k in aliases))
            self.assertEqual(len(set(aliases)), len(aliases))
