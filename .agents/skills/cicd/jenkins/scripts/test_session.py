# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import workflow as w
from session import session


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.directory / "session.json"
        self.enterContext(redirect_stdout(io.StringIO()))
        session.start(self.directory)
        self.addCleanup(session.__init__)
        self.url = "https://example.org/ci"
        self.source = "https://bitbucket.org/example/app/src/master/qa.Jenkinsfile"
        self.client = w.Controller(self.url)
        self.client.auth = "private-header"

    def test_repeated_action_and_isolation(self):
        session.begin(self.url, "B")
        session.remember("job", "qa/app")
        session.stage("menu")
        session.start(self.directory)
        with patch("builtins.input", return_value=""):
            session.begin(self.url, "B")
            self.assertEqual(session.ask("job", "Job"), "qa/app")
            session.begin(self.url, "D")
            self.assertEqual(session.ask("job", "Job"), "")
            session.begin(self.url + "2", "B")
            self.assertEqual(session.ask("job", "Job"), "")
        session.clear()
        self.assertFalse(self.path.exists())

    def test_resume_scm_with_fresh_login(self):
        with patch.object(self.client, "health", return_value={}), \
                patch.object(self.client, "read", return_value={"jobs": []}), \
                patch("builtins.input", side_effect=["C", "team/demo", self.source, "", "", "2", KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                w.operate(self.client)
        session.start(self.directory)
        self.assertEqual(session.last["fields"]["script"], "qa.Jenkinsfile")
        self.assertEqual(session.last["stage"], "draft")
        self.assertNotIn("private-header", self.path.read_text())
        start = session.start
        with patch.object(session, "start", side_effect=lambda: start(self.directory)), \
                patch.object(w.Controller, "health", return_value={}), \
                patch.object(w.Controller, "read", side_effect=[{"authenticated": True}, {"jobs": []}, {"plugins": []}]), \
                patch.object(w.Controller, "request") as request, patch("sys.stdin.isatty", return_value=True), \
                patch("getpass.getpass", return_value="private-token") as token, \
                patch("builtins.input", side_effect=["R", "private-user", "private-id", "C", "", "0", "0"]) as prompts:
            w.main()
        request.assert_not_called()
        token.assert_called_once()
        self.assertIn("Jenkins credential ID", prompts.call_args_list[2].args[0])
        self.assertNotIn("private-", self.path.read_text())
        self.assertEqual(session.last["stage"], "menu")

    def test_no_secret_or_approval_fields(self):
        session.begin(self.url, "C", True)
        for field in ("username", "password", "token", "credential", "parameters", "approval", "body"):
            session.remember(field, "secret-fixture")
        for value in ("https://user:secret-fixture@example.org/repo", "https://example.org/app?token=secret-fixture"):
            session.remember("source", value)
        self.assertNotIn("secret-fixture", self.path.read_text())

    def test_no_replay_after_submission(self):
        session.begin(self.url, "B", True)
        session.remember("job", "demo")
        with patch("http.client.HTTPSConnection") as transport:
            transport.return_value.request.side_effect = KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):
                self.client.request("job/demo/build", body=b"private-parameter")
        self.assertEqual(json.loads(self.path.read_text())["last"]["stage"], "submitted")
        self.assertNotIn("private-", self.path.read_text())
        start = session.start
        with patch.object(session, "start", side_effect=lambda: start(self.directory)), \
                patch.object(w, "connect", return_value=self.client), patch.object(w, "operate") as operate, \
                patch("builtins.input", side_effect=["R", "0"]):
            w.main()
        operate.assert_called_once_with(self.client, "")

    def test_verified_credential_resumes_by_id(self):
        import scm
        session.begin(self.url, "C", True)
        with patch("builtins.input", side_effect=["", "", "3", "private-id"]), \
                patch.object(scm, "store_credential") as store:
            scm.scm_pipeline(self.client, "", self.source, w.menu)
        store.assert_called_once()
        session.start(self.directory)
        self.assertEqual(session.last["fields"]["checkout"], "2")
        self.assertNotIn("private-id", self.path.read_text())

    def test_disabled_state_ignores_previous_data(self):
        session.begin(self.url, "C")
        previous = self.path.read_bytes()
        with patch.dict("os.environ", {"JENKINS_NO_STATE": "1"}):
            session.start()
            self.assertFalse(session.last)
            session.begin(self.url, "D")
        self.assertEqual(self.path.read_bytes(), previous)

    def test_invalid_state(self):
        for bad in ("{", "null", '{"last":{},"defaults":{}}'):
            self.path.write_text(bad)
            session.start(self.directory)
            self.assertFalse(session.last)

    def test_source_change_resets_defaults(self):
        session.begin(self.url, "C")
        session.remember("source", self.source)
        session.remember("branch", "custom")
        session.remember("script", "custom.Jenkinsfile")
        session.begin(self.url, "C")
        session.remember("source", self.source.replace("example", "other"))
        with patch("builtins.input", return_value=""):
            self.assertEqual(session.ask("branch", "Branch", "main"), "main")
            self.assertEqual(session.ask("script", "File", "Jenkinsfile"), "Jenkinsfile")
