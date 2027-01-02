# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Offline queue, build verification and console tests."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from controller import ApiError, Problem
from test_checkout_review import LOG
import build_monitor as monitor
import requirements_check
import logbook
import workflow
from session import session

PATH = "job/team/job/demo/"
QUEUE = {"id": 9, "task": {"fullName": "team/demo"}, "executable": {"number": 42}}
DONE = {"queueId": 9, "number": 42, "building": False, "result": "FAILURE"}
RECEIPT = (201, {"Location": "https://ci.example/ci/queue/item/9/"}, b"")


class Tracking(unittest.TestCase):
    def test_missing_binding(self):
        report = Mock(notes=[])
        report.checkout.failures = False
        lines = monitor.filtered("ERROR: Could not find credentials entry with ID 'qa_runsys_io_key'\npassword=hidden", report)
        self.assertIn("qa_runsys_io_key", str(lines))
        self.assertNotIn("hidden", str(lines))

    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(logbook, "root", None))
        self.enterContext(patch.object(logbook, "current", None))
        self.enterContext(patch("time.sleep"))
        self.enterContext(patch("sys.stdin.isatty", return_value=False))
        self.enterContext(patch.dict(session.__dict__, {}, clear=False))
        session.start(self.tmp / "defaults")
        logbook.start(self.tmp)
        self.c = Mock(url="https://ci.example/ci", auth=True)
        self.c.health.return_value = {}
        self.c.request.return_value = (200, {}, (LOG + "\nsecret-fixture\n+ echo token=private").encode())

    def test_failed_go_tests_then_deployment(self):
        import credential_repair
        text = """[Pipeline] { (Unit Tests)
Query: could not match actual sql: SELECT * FROM \x60rs_website\x60 with expected regexp SELECT FROM \x60website\x60
--- FAIL: TestWebsite (0.00s)
panic: Not Valid Url: hidden-host
Mock does not implement dals.WebsiteDal (missing method FindAllHosts)
[Pipeline] { (Build QA Binary)
[Pipeline] { (Deploy to QA)
ERROR: Could not find credentials entry with ID 'qa_runsys_io_key'
Finished: FAILURE"""
        self.c.request.return_value = (200, {}, text.encode())
        report = requirements_check.Report()
        saved = monitor.capture(self.c, PATH, 9, "FAILURE", report)
        log = saved.read_text()
        for phrase in ("rs_website", "expected website", "URL validation", "FindAllHosts", "Release risk", "qa_runsys_io_key"):
            self.assertIn(phrase, log)
            self.assertIn(phrase, self.out.getvalue())
        before = self.out.tell()
        diagnostic = requirements_check.Report()
        with patch.object(self.c,"request",return_value=(200,{},text.encode())):
            monitor.capture(self.c, PATH, 9, "FAILURE", diagnostic, announce=False)
        requirements_check.report_job(diagnostic)
        shown = self.out.getvalue()[before:]
        for phrase in ("Release risk", "FindAllHosts", "qa_runsys_io_key"):
            self.assertEqual(shown.count(phrase), 1)
        self.assertNotIn("hidden-host", log)
        self.assertEqual(report.bindings, {"qa_runsys_io_key"})
        report.groovy.append(("file", "withCredentials([file(credentialsId: 'qa_runsys_io_key', variable: 'SECRET')])", None))
        with patch.object(credential_repair, "inspect_ids", return_value=set()) as ids:
            credential_repair.check_bindings(self.c, PATH, report)
            ids.assert_called_once_with(self.c, "job/team/")
        self.assertIn("Secret file", self.out.getvalue())
        self.c.request.assert_called_once()

    def test_guided_build_revisit_and_ai(self):
        import guided_build
        from runtime import ui
        session.begin(self.c.url, "R", True)
        self.c.read.side_effect = [dict(name="demo", buildable=True), QUEUE, DONE]
        self.c.request.side_effect = [RECEIPT, self.c.request.return_value]
        menu = Mock(side_effect=["T", "B", "K", "K", "K", "K", "N", "N", "N", "L", "N", "A", "0"])
        with patch("builtins.input", side_effect=["team/demo", "BUILD team/demo"]), patch.object(
                ui, "view_logs") as viewer, patch.object(ui, "VT", True), patch.object(
                ui, "reader") as reader, patch("skill_ai.help_session") as assistant:
            guided_build.run(self.c, menu, workflow.change)
        self.assertEqual([x.args[0] for x in self.c.request.call_args_list], [PATH+"build", PATH+"42/consoleText"])
        reader.assert_called_once()
        self.assertIn("FULL console", reader.call_args.args[0])
        viewer.assert_called_once()
        self.assertIn("build-42-", viewer.call_args.args[2]()[0][1].name)
        evidence = assistant.call_args.kwargs["evidence"]
        self.assertIn("FAILURE", evidence)
        self.assertIn("Prepare", evidence)
        self.assertNotIn("secret-fixture", evidence)

    def test_existing_build_full_view_and_ai_without_submission(self):
        import guided_build
        from runtime import ui
        session.begin(self.c.url, "R", True)
        self.c.read.return_value = DONE
        lines = [
            "[Pipeline] withDockerContainer",
            "$ docker run --env PASSWORD=hidden-command demo",
            "diagnostic context for operator",
            "Authorization: Bearer hidden-token",
            "-----BEGIN OPENSSH PRIVATE KEY-----",
            "hidden-material",
            "-----END OPENSSH PRIVATE KEY-----",
            "[Pipeline] End of Pipeline",
            "java.io.IOException: Failed to run image 'demo'. Error: docker: Error response from daemon: "
            'invalid mount config for type "bind": bind source path does not exist: /etc/ssh/ssh_known_hosts.',
            "    at PluginClassLoader for docker-workflow//example.Docker.run(Docker.java:148)",
        ] + ["    at example.Frame.run(Frame.java:10)"] * 500 + ["Finished: FAILURE"]
        self.c.request.return_value = (200, {}, "\n".join(lines).encode())
        change = Mock()
        with patch("builtins.input", side_effect=["team/demo", "42", "1-10"]), \
                patch.object(ui, "view_logs") as summary, patch.object(ui, "VT", True), \
                patch.object(ui, "reader") as reader, patch("skill_ai.help_session") as assistant:
            guided_build.run(self.c, Mock(side_effect=["T","E","F","L","A","V","0"]), change)
        change.assert_not_called()
        self.c.read.assert_called_once_with(PATH+"42/","number,building,result")
        self.c.request.assert_called_once_with(PATH+"42/consoleText")
        self.assertEqual(reader.call_count, 2)
        summary.assert_called_once()
        local = reader.call_args.args[1]
        self.assertEqual(len(local),len(lines))
        self.assertIn("Docker.run", local[9])
        saved = summary.call_args.args[2]()[0][1].read_text("ascii")
        auto, selected = [call.kwargs["evidence"] for call in assistant.call_args_list]
        for output in (saved, auto, selected):
            self.assertIn("bind source path does not exist: /etc/ssh/ssh_known_hosts", output)
            self.assertIn("java.io.IOException", output)
        self.assertNotIn("diagnostic context", auto + saved)
        self.assertIn("diagnostic context", selected)
        for private in ("hidden-command","hidden-token","hidden-material"):
            self.assertNotIn(private, "\n".join(local)+saved+auto+selected)

    def test_ssh_setup_before_build(self):
        import guided_build
        session.begin(self.c.url, "R", True)
        change = Mock()
        with patch("builtins.input",return_value="team/demo"), patch("deployment.enroll") as enroll:
            menu = Mock(side_effect=["T","H","0"])
            guided_build.run(self.c,menu,change)
            enroll.assert_called_once_with(self.c,PATH,menu)
            self.assertIn("H",menu.call_args_list[1].args[1])
        change.assert_not_called()

    def test_latest_pins_build_without_submitting(self):
        import guided_build
        session.begin(self.c.url, "R", True)
        self.c.read.side_effect = [{"lastBuild":{"number":42}}, DONE]
        change = Mock()
        with patch("builtins.input", side_effect=["team/demo","Latest"]), patch.object(monitor,"capture",return_value=None) as capture:
            guided_build.run(self.c, Mock(side_effect=["T","E","0"]), change)
        self.assertEqual(self.c.read.call_args_list[0].args,(PATH,"lastBuild[number]"))
        self.assertEqual(self.c.read.call_args.args[0],PATH+"42/")
        self.assertEqual(capture.call_args.args[2],42)
        change.assert_not_called()

    def test_latest_empty_or_running_never_falls_back(self):
        import guided_build
        for replies in ([{"lastBuild":None}], [{"lastBuild":{"number":42}},dict(DONE,building=True)]):
            session.begin(self.c.url, "R", True)
            self.c.read.side_effect = replies
            change = Mock()
            with patch("builtins.input",side_effect=["team/demo","latest"]):
                guided_build.run(self.c, Mock(side_effect=["T","E","0"]), change)
            change.assert_not_called()
            self.c.request.assert_not_called()

    def test_wrong_build_number_stops_before_console(self):
        import guided_build
        session.begin(self.c.url, "R", True)
        self.c.read.return_value = DONE
        change = Mock()
        with patch("builtins.input", side_effect=["team/demo","41"]):
            guided_build.run(self.c, Mock(side_effect=["T","E","0"]), change)
        change.assert_not_called()
        self.c.request.assert_not_called()

    def test_history_selects_exact_build_and_returns_without_submission(self):
        import guided_build
        from runtime import ui
        self.c.read.side_effect = [{"jobs":[{"name":"demo"}]},
            {"allBuilds":[dict(DONE,number=i) for i in range(52,41,-1)]},
            {"allBuilds":[DONE]}, {"allBuilds":[DONE]}, {"jobs":[]}]
        menu = Mock(side_effect=["A","N","A","0","0","0"])
        with patch.object(ui,"VT",True), patch.object(ui,"reader") as reader:
            guided_build.history(self.c,menu)
        reader.assert_called_once()
        self.assertIn("#42",reader.call_args.args[0])
        self.assertIn("{10,21}",self.c.read.call_args_list[2].args[1])
        self.c.request.assert_called_once_with("job/demo/42/consoleText")

    def test_console_ai_snapshot_lifetime_and_selection(self):
        import guided_build
        from runtime import ui
        paths = []
        def verify(slug,path,lines,cursor):
            self.assertTrue(path.is_absolute())
            self.assertEqual(cursor,2)
            self.assertNotIn("token=private",path.read_text("utf8"))
            self.assertEqual(path.read_text("utf8").splitlines(),lines)
            paths.append(path)
        with patch.object(ui,"VT",True), patch("skill_ai.log_session",side_effect=verify), \
                patch.object(ui,"reader",side_effect=lambda *a,**kw: kw["assistant"](2)):
            guided_build.run(self.c,Mock(return_value="0"),None,existing_build=("team/demo",42,"FAILURE"))
        self.assertFalse(paths[0].exists())

    def test_guided_folder_pages(self):
        import guided_build
        folder = dict(name="team", _class="com.cloudbees.hudson.plugins.folder.Folder")
        page = {"jobs": [dict(name=str(i)) for i in range(10)] + [folder]}
        self.c.read.side_effect = [page, {"jobs":[folder]}, page, {"jobs":[folder]},
                                   {"jobs":[]}, {"jobs":[folder]}, {"jobs":[dict(name="demo")]}]
        menu = Mock(side_effect=["N", "P", "N", "A", "0", "A", "A"])
        self.assertEqual(guided_build.browse(self.c, menu), "team/demo")
        self.assertIn("{10,21}", self.c.read.call_args_list[1].args[1])
        self.assertEqual(self.c.read.call_args.args[0], "job/team/")
        self.c.request.assert_not_called()

    def test_guided_retry_tracks_original_queue(self):
        import guided_build
        from runtime import ui
        self.c.read.side_effect = [dict(name="demo", buildable=True), Problem("timeout"), QUEUE, DONE]
        self.c.request.side_effect = [RECEIPT, self.c.request.return_value]
        menu = Mock(side_effect=["T", "B", "K", "N", "Q", "0"])
        with patch("builtins.input", side_effect=["team/demo", "BUILD team/demo"]), patch.object(ui, "view_logs"):
            guided_build.run(self.c, menu, workflow.change)
        self.assertEqual([x.args[0] for x in self.c.request.call_args_list], [PATH+"build", PATH+"42/consoleText"])
        self.assertEqual([x.args[0] for x in self.c.read.call_args_list][1:3], ["queue/item/9/"]*2)

    def test_guided_cancel(self):
        import guided_build
        self.c.read.return_value = dict(name="demo", buildable=True)
        with patch("builtins.input", side_effect=["team/demo", ""]):
            guided_build.run(self.c, Mock(side_effect=["T", "B", "0"]), workflow.change)
        self.c.request.assert_not_called()

    def test_http_round_trip(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        import threading
        import json
        from controller import Controller
        requests = []

        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                requests.append(("POST", self.path))
                self.send_response(201)
                self.send_header("Location", "/ci/queue/item/9/")
                self.end_headers()

            def do_GET(self):
                route = self.path.split("?")[0]
                requests.append(("GET", route))
                rows = {"/ci/job/team/job/demo/api/json": {"name":"demo", "buildable":True, "color":"red", "inQueue":False},
                        "/ci/queue/item/9/api/json": QUEUE,
                        "/ci/job/team/job/demo/42/api/json": DONE}
                self.send_response(200)
                self.end_headers()
                self.wfile.write(LOG.encode() if route.endswith("consoleText") else json.dumps(rows[route]).encode())

        server = self.enterContext(HTTPServer(("127.0.0.1", 0), Endpoint))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        client = Controller("http://127.0.0.1:%d/ci" % server.server_port)
        client.auth = "fixture"
        session.begin(client.url, "B", True)
        session.remember("job", "team/demo")
        with patch.object(client, "health", return_value={}), patch("workflow.menu", side_effect=["B", "0"]), patch(
                "builtins.input", side_effect=["", "BUILD team/demo"]):
            workflow.operate(client)
        self.assertIn("Final result | team/demo #42 FAILURE", self.out.getvalue())
        self.assertNotIn("JOB CHECK", self.out.getvalue())
        self.assertEqual(requests, [("GET","/ci/job/team/job/demo/api/json"),
                                    ("POST","/ci/job/team/job/demo/build"),
                                    ("GET","/ci/queue/item/9/api/json"),
                                    ("GET","/ci/job/team/job/demo/42/api/json"),
                                    ("GET","/ci/job/team/job/demo/42/consoleText")])
        self.assertIn("working-key", self.out.getvalue())

    def test_cancel_before_post(self):
        self.c.read.return_value = dict(name="demo", buildable=True, color="red", inQueue=False)
        with patch("builtins.input", return_value=""), patch("workflow.review") as review:
            workflow.change(self.c, "Build", "team/demo", PATH, check=True)
        review.assert_not_called()
        self.c.request.assert_not_called()
        self.assertIn("No new build submitted", self.out.getvalue())

    def test_submit_once_and_follow(self):
        session.begin(self.c.url, "B", True)
        self.c.read.side_effect = [
            dict(name="demo", buildable=True), {"id": 9, "blocked": True}, QUEUE,
            ApiError(404, "Starting"), dict(DONE, building=True, result=None), DONE]
        self.c.request.side_effect = [RECEIPT, self.c.request.return_value]
        with patch("builtins.input", return_value="BUILD team/demo"):
            result = workflow.change(self.c, "Build", "team/demo", PATH)
        self.assertEqual(result, "FAILURE")
        self.assertEqual([call.args[0] for call in self.c.request.call_args_list],
                         [PATH+"build", PATH+"42/consoleText"])
        self.assertEqual(session.last["action"], "Q")
        self.assertEqual(session.last["fields"]["number"], "9")
        self.assertIn("working-key", self.out.getvalue())
        self.assertIn("Prepare", self.out.getvalue())
        files = [p for p in logbook.files() if "-build-42-" in p.name]
        self.assertEqual(len(files), 1)
        text = files[0].read_text()
        for expected in ("team/demo", "Stage | Prepare", "Credential unavailable", "Result | FAILURE"):
            self.assertIn(expected, text)
        for private in ("secret-fixture", "hidden", "token=private", "working-key", "old_key"):
            self.assertNotIn(private, text)
        logbook.event("SESSION", "next")
        with patch("terminal.LIVE", False), patch("terminal.COLOR", False):
            logbook.view()
        self.assertIn("jenkins-build", self.out.getvalue())

    def test_expired_queue_only_matches_correct_build(self):
        self.c.read.side_effect = [ApiError(404,"Expired"), {"builds":[dict(DONE,queueId=88,number=44),DONE]},
                                   dict(DONE,result="SUCCESS")]
        self.c.request.return_value = (200,{},b"Finished: SUCCESS")
        self.assertEqual(monitor.follow(self.c,9,PATH), "SUCCESS")
        self.c.request.assert_called_once_with(PATH+"42/consoleText")

    def test_unverified(self):
        for rows in [[dict(QUEUE,id=10)], [dict(QUEUE,task={"fullName":"other"})],
                     [QUEUE,dict(DONE,queueId=88)], [ApiError(404,"Expired"),{"builds":[]}],
                     [{"id":9}], [KeyboardInterrupt()]]:
            self.c.read.side_effect = rows
            self.assertEqual(monitor.follow(self.c,9,PATH,timeout=0),"UNKNOWN")
        self.c.request.assert_not_called()

    def test_cancelled(self):
        self.c.read.return_value = {"id":9, "cancelled":True}
        self.assertEqual(monitor.follow(self.c,9),"CANCELLED")
        self.c.request.assert_not_called()

    def test_log_denied_result_preserved(self):
        self.c.read.side_effect = [QUEUE, DONE]
        self.c.request.return_value = (403,{},b"login")
        self.assertEqual(monitor.follow(self.c,9),"FAILURE")
        self.assertIn("Console unavailable", self.out.getvalue())

    def test_guided_readbacks(self):
        from explorer import verify_guided
        self.c.read.side_effect = [dict(id=9, cancelled=True), dict(DONE, result="ABORTED")]
        verify_guided(self.c, "queue/cancelItem", [("id", "9")])
        verify_guided(self.c, PATH+"42/stop", [])
        self.assertIn("cancellation verified", self.out.getvalue())
        self.assertIn("ABORTED verified", self.out.getvalue())
        self.c.request.assert_not_called()

    def test_receipt_required(self):
        for code in (200,201,302,400,403):
            with self.assertRaises(Problem):
                monitor.submitted(self.c,PATH,code,{})
        self.c.read.assert_not_called()

    def test_historical_job_scan(self):
        self.c.read.return_value = DONE
        self.c.request.side_effect = [(200,{},b"<flow-definition/>"), self.c.request.return_value]
        report = requirements_check.inspect(self.c, PATH, build="42")
        self.assertEqual(report.checkout.replacement(), "working-key")
        self.assertTrue(any("-build-42-" in p.name for p in logbook.files()))
