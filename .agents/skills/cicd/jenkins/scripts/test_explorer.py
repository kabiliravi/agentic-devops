# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

import explorer
import workflow as w


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_PATCH(self):
        self.server.seen = (self.path, self.headers["Content-Type"],
                            self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"result":"SUCCESS","private":"hidden-fixture"}')


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.output = io.StringIO()
        self.enterContext(redirect_stdout(self.output))
        self.c = w.Controller("http://example.org:8080/ci")

    def test_remote_http_opt_in(self):
        responses = [(403, {}, b""), (200, {}, b'{"authenticated":true}'),
                     (200, {"X-Jenkins": "test"}, b'{"jobs":[]}')]
        with patch.object(w.Controller, "request", side_effect=responses), \
                patch("builtins.input", side_effect=[self.c.url, "A", "y", "user"]), \
                patch("sys.stdin.isatty", return_value=True), patch("getpass.getpass", return_value="fixture"):
            connected = w.connect()
        self.assertTrue(connected.auth)
        self.assertTrue(connected.http_opt_in)
        self.assertFalse(w.Controller(connected.url).allows_token)
        self.assertNotIn("fixture", self.output.getvalue())

    def test_anonymous_upgrade(self):
        with patch("builtins.input", side_effect=["L", "A", "y", "0"]), \
                patch.object(self.c, "login", return_value={}) as login:
            w.operate(self.c)
        login.assert_called_once()
        self.assertTrue(self.c.http_opt_in)

    def test_path_isolation(self):
        for path in ("https://example.org", "//host", "../x", "%252e%252e/x",
                     "a%2F..%2Fx", "api/json?x", "x%0d%0a", "abc\\def"):
            with self.assertRaises(w.Problem):
                explorer.route_for(path)
        self.assertEqual(explorer.route_for("/job/my app/"), "job/my%20app/")

    def test_xml_query(self):
        with patch.object(self.c, "request", return_value=(200, {}, b"")) as request, \
                patch("builtins.input", side_effect=["2", "", "exclude", "x", "exclude", "y", ""]):
            explorer.explore(self.c, w.menu)
        self.assertEqual(request.call_args.args[:2], ("api/xml", [("exclude", "x"), ("exclude", "y")]))

    def test_no_anonymous_delete(self):
        with patch.object(self.c, "request") as request, \
                patch("builtins.input", side_effect=["4", "DELETE", "job/demo", ""]), \
                self.assertRaises(w.Problem):
            explorer.explore(self.c, w.menu)
        request.assert_not_called()

    def test_cancel_stop(self):
        self.c.auth = "fixture"
        with patch.object(self.c, "health", return_value={}), patch.object(self.c, "request") as request, \
                patch("builtins.input", side_effect=["5", "2", "team/demo", "12", ""]):
            explorer.explore(self.c, w.menu)
        request.assert_not_called()

    def test_guided_builds(self):
        for key,action in (("B","Build"),("P","Parameters")):
            with patch.object(w,"change") as change, patch("builtins.input",side_effect=["G",key,"team/demo"]):
                explorer.explore(self.c,w.menu)
                change.assert_called_once_with(self.c,action,"team/demo","job/team/job/demo/",check=True)

    def test_copy(self):
        self.c.auth = "fixture"
        with patch.object(self.c, "health", return_value={}), \
                patch.object(self.c, "read", return_value={"name":"copy"}) as read, \
                patch.object(self.c, "request", return_value=(302, {}, b"")) as request, \
                patch("builtins.input", side_effect=["5", "1", "team/demo", "copy", "POST /job/team/createItem"]):
            explorer.explore(self.c, w.menu)
        read.assert_called_once_with("job/team/job/copy/", "name")
        self.assertEqual(request.call_args.args[0], "job/team/createItem")
        self.assertIn(("from", "demo"), request.call_args.args[1])

    def test_upload(self):
        with patch("builtins.input", side_effect=["INPUT", ""]), \
                patch.object(explorer, "read_file", return_value=("test.txt", b"uploaded")):
            data, mime = explorer.multipart([("NAME", "sample")])
        self.assertIn(b'name="INPUT"; filename="test.txt"', data)
        self.assertIn(b"uploaded", data)
        self.assertIn(mime.split("=")[1].encode(), data)

    def test_patch_on_loopback(self):
        server = self.enterContext(HTTPServer(("127.0.0.1", 0), Endpoint))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        c = w.Controller("http://127.0.0.1:%d/ci" % server.server_port)
        c.auth = "fixture"
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        body = folder / "body.json"
        body.write_bytes(b'{"x":1}')
        with patch.object(c, "health", return_value={}), patch.object(Path, "home", return_value=folder), \
                patch("builtins.input", side_effect=["4", "PATCH", "/plugin/example", "a", "b c", "", "3",
                                                     str(body), "PATCH /plugin/example", "SAVE"]):
            explorer.explore(c, w.menu)
        self.assertEqual(server.seen, ("/ci/plugin/example?a=b+c", "application/json", body.read_bytes()))
        self.assertIn("SUCCESS", self.output.getvalue())
        self.assertNotIn("hidden-fixture", self.output.getvalue())
        self.assertEqual(len(list(folder.glob("*.bin"))), 1)
