# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import socket
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch, Mock
from xml.etree import ElementTree

import install
import workflow as w


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.paths.append(self.path)
        self.send_response(302 if self.path.startswith("/redirect") else 200)
        self.send_header("Location", "/ci/")
        self.send_header("X-Jenkins", "test")
        self.end_headers()
        self.wfile.write(b'{"jobs":[]}' if self.path.startswith("/ci/") else b"<html>")


class Tests(unittest.TestCase):
    def setUp(self):
        self.out = io.StringIO()
        self.enterContext(redirect_stdout(self.out))

    def test_retry_and_redirect(self):
        server = self.enterContext(HTTPServer(("127.0.0.1", 0), Handler))
        server.paths = []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d" % server.server_port
        with patch("builtins.input", side_effect=["bad", url+"/redirect", url, url+"/ci/"]):
            self.assertEqual(w.connect().url, url+"/ci")
        self.assertEqual(len(server.paths), 3)
        self.assertTrue(server.paths[-1].startswith("/ci/api/json?"))

    def test_token_help_before_http_consent(self):
        c = w.Controller("http://example.org:8080/ci")
        with patch("builtins.input", side_effect=["T", "0"]), patch.object(c, "request") as request:
            self.assertIsNone(w.secure_address(c))
            request.assert_not_called()
        self.assertFalse(c.allows_token)
        self.assertIn("http://127.0.0.1:8080/ci/me/security", self.out.getvalue())

    def test_token_help_during_login(self):
        c = w.Controller("https://example.org/jenkins")
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=["?", ""]), \
                patch("getpass.getpass") as token, self.assertRaises(w.Problem):
            c.login()
        token.assert_not_called()
        self.assertIn("https://example.org/jenkins/me/security", self.out.getvalue())

    def test_invalid_urls(self):
        for suffix in ("user@host", "host?key", "host/../", "host:99999", "host\\test", "host/#a"):
            with self.assertRaises(w.Problem):
                w.Controller("https://" + suffix)

    def test_http_confirmation(self):
        for answer in ("", "N", "http", "y", "Y", "yes"):
            c = w.Controller("http://example.org")
            with patch("builtins.input",side_effect=["A",answer,"0"]):
                result=w.secure_address(c)
            allowed=answer.lower() in ("y","yes")
            self.assertEqual(c.http_opt_in,allowed)
            self.assertEqual(result,c.url if allowed else None)

    def test_http_no_login(self):
        with self.assertRaises(w.Problem):
            w.Controller("http://example.org").login()

    def test_http_tunnel(self):
        with patch.object(w.Controller, "health", side_effect=[None, None]), \
                patch.object(w.Controller, "login", autospec=True, return_value={}) as login, \
                patch("builtins.input", side_effect=["http://example.org:8080/ci/", "2", "y"]):
            client = w.connect()
        self.assertEqual(client.url, "http://127.0.0.1:18080/ci")
        login.assert_called_once_with(client)
        self.assertIn("18080:127.0.0.1:8080", self.out.getvalue())

    def test_http_back(self):
        with patch.object(w.Controller, "request", return_value=(403, {}, b"")), \
                patch("builtins.input", side_effect=["http://example.org", "2", "n", "0"]), \
                patch("getpass.getpass") as token:
            self.assertIsNone(w.connect())
            token.assert_not_called()

    def test_https_retry(self):
        with patch.object(w.Controller, "health", return_value=None), \
                patch.object(w.Controller, "login", side_effect=[w.Problem("denied"), {}]), \
                patch("builtins.input", side_effect=["http://example.org", "1", "https://example.org", "1"]):
            self.assertEqual(w.connect().url, "https://example.org")

    def test_windows_menu(self):
        with patch.object(w, "FANCY", True), patch.object(w.os, "name", "nt"), \
                patch("builtins.input", return_value="0"):
            w.menu("Jenkins", {"0": "Exit"})
        self.assertNotIn("\x1b", self.out.getvalue())

    def test_login_failure_forgets_auth(self):
        c = w.Controller("https://example.org")
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="user"), \
                patch("getpass.getpass", return_value="fixture"), patch.object(c, "request", return_value=(403, {}, b"")):
            with self.assertRaises(w.Problem):
                c.login()
        self.assertIsNone(c.auth)
        self.assertNotIn("fixture", self.out.getvalue())

    def test_create(self):
        c = Mock()
        c.health.return_value = {}
        c.read.side_effect = [{"jobs": []}, {"name": "demo", "color": "disabled",
                              "_class": "org.jenkinsci.plugins.workflow.job.WorkflowJob"}]
        c.request.return_value = (200, {}, b"")
        file = Path(__file__).resolve().parents[1] / "assets" / "Jenkinsfile"
        with patch("builtins.input", side_effect=[str(file), "CREATE team/demo"]):
            w.change(c, "Create", "team/demo", w.job_path("team/demo"))
        route, query, body, mime = c.request.call_args.args
        self.assertEqual((route, query), ("job/team/createItem", {"name": "demo"}))
        xml = ElementTree.fromstring(body)
        self.assertEqual(xml.findtext("definition/script"), file.read_text())
        self.assertEqual(xml.findtext("definition/sandbox"), "true")
        self.assertEqual(xml.findtext("disabled"), "true")

    def test_missing_folder_trace(self):
        c = w.Controller("https://example.org")
        c.auth = "private-header-fixture"
        responses = [(200, {"X-Jenkins": "test"}, b'{"jobs":[]}'), (404, {}, b""),
                     (200, {}, b'{"jobs":[{"name":"QA","_class":"example.Folder"}]}')]
        with patch.object(c, "request", side_effect=responses) as calls, \
                patch("builtins.input", side_effect=["V", "C", "qa/demo.Jenkinsfile", "", "0"]):
            w.operate(c)
        self.assertEqual([r.args[0] for r in calls.call_args_list], ["api/json", "job/qa/api/json", "api/json"])
        self.assertTrue(all(len(r.args) == 2 for r in calls.call_args_list))
        text = self.out.getvalue()
        self.assertIn("GET /job/qa/api/json", text)
        self.assertIn("QA", text)
        self.assertNotIn("private-header-fixture", text)
        self.assertNotIn("Inspect job and queue", text)

    def test_retarget_create(self):
        c = Mock()
        c.health.return_value = {}
        c.read.side_effect = [w.ApiError(404, "missing"), {"jobs": []}, {"jobs": []},
                              {"name": "demo", "color": "disabled", "_class": "example.WorkflowJob"}]
        c.request.return_value = (200, {}, b"")
        with patch("builtins.input", side_effect=["QA/demo", "CREATE QA/demo"]), \
                patch.object(w, "pipeline", return_value=b"<flow-definition/>") as source:
            w.change(c, "Create", "qa/demo", "job/qa/job/demo/")
        source.assert_called_once_with(c, "job/QA/")
        self.assertEqual(c.request.call_args.args[0], "job/QA/createItem")
        self.assertEqual(c.read.call_args.args[0], "job/QA/job/demo/")

    def test_no_overwrite(self):
        c = Mock()
        c.health.return_value = {}
        c.read.return_value = {"jobs": [{"name": "demo"}]}
        with self.assertRaises(w.Problem):
            w.change(c, "Create", "demo", "job/demo/")
        c.request.assert_not_called()

    def test_build_tab_requires_enter(self):
        name = "qa-runsys-host-crud-api"
        for keys, submits in [(["tab", "enter"], True),
                              ([*"BUILD ", "tab", "enter"], True),
                              (["J", "enter", "tab", "enter"], True),
                              (["tab", "bs", "enter"], False),
                              (["X", "tab", "enter"], False),
                              (["enter"], False)]:
            c = Mock()
            c.health.return_value = {}
            c.read.return_value = {"name": name, "buildable": True}
            c.request.return_value = (201, {"Location": "/ci/queue/item/9/"}, b"")
            def events():
                for k in keys:
                    c.request.assert_not_called()
                    yield k
            with self.subTest(keys=keys), patch.object(w.ui, "LIVE", True), patch.object(
                    self.out, "isatty", return_value=True), patch.object(w.ui, "key", side_effect=events()), patch.object(
                    w, "review", return_value=True):
                w.change(c, "Build", name, "job/" + name + "/", check=True)
                self.assertEqual(c.request.call_count, int(submits))

    def test_build(self):
        c = Mock()
        c.health.return_value = {}
        c.read.return_value = {"name": "demo", "buildable": True}
        c.request.return_value = (201, {"Location": "/ci/queue/item/9/"}, b"")
        with patch("builtins.input", side_effect=["", "a & b", "PARAMETERS demo"]):
            w.change(c, "Build", "demo", "job/demo/")
            c.request.assert_not_called()
            c.read.return_value["property"]=[{"parameterDefinitions":[{"name":"LABEL","type":"StringParameterDefinition"}]}]
            w.change(c, "Parameters", "demo", "job/demo/")
        self.assertEqual(c.request.call_args.args[2], b"LABEL=a+%26+b")
        self.assertIn("queue ID 9", self.out.getvalue())

    def test_install(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        file = root / "fixture.war"
        file.write_bytes(b"fixture")
        self.enterContext(patch.object(Path, "home", return_value=root))
        self.enterContext(patch("install.shutil.which", return_value="java"))
        self.enterContext(patch("install.os.geteuid", create=True, return_value=1000))
        self.enterContext(patch("install.platform"))
        run = self.enterContext(patch("install.subprocess.run"))
        run.return_value = Mock(returncode=0, stderr=b'openjdk version "21.0"', stdout=b"")
        host = socket.gethostname()
        with patch("builtins.input", side_effect=[host, str(file), "0"*64]):
            with self.assertRaises(w.Problem):
                install.install()
        self.assertFalse((root / "jenkins-local").exists())
        with patch("builtins.input", side_effect=[host, str(file), install.digest(file), "30001", "INSTALL "+host]):
            install.install()
        self.assertEqual((root / "jenkins-local/jenkins.war").read_bytes(), b"fixture")
        self.assertIn("--httpListenAddress=127.0.0.1", run.call_args.args[0])
