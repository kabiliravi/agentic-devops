# SPDX-License-Identifier: GPL-3.0-or-later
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

    def test_invalid_urls(self):
        for suffix in ("user@host", "host?key", "host/../", "host:99999", "host\\test", "host/#a"):
            with self.assertRaises(w.Problem):
                w.Controller("https://" + suffix)

    def test_http_no_login(self):
        with self.assertRaises(w.Problem):
            w.Controller("http://example.org").login()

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

    def test_no_overwrite(self):
        c = Mock()
        c.health.return_value = {}
        c.read.return_value = {"jobs": [{"name": "demo"}]}
        with self.assertRaises(w.Problem):
            w.change(c, "Create", "demo", "job/demo/")
        c.request.assert_not_called()

    def test_build(self):
        c = Mock()
        c.health.return_value = {}
        c.read.return_value = {"name": "demo", "buildable": True}
        c.request.return_value = (201, {"Location": "/ci/queue/item/9/"}, b"")
        with patch("builtins.input", side_effect=["", "LABEL", "a & b", "", "PARAMETERS demo"]):
            w.change(c, "Build", "demo", "job/demo/")
            c.request.assert_not_called()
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

