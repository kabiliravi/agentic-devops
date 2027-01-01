# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import controller


class LoginTests(unittest.TestCase):
    def test_http_save_and_resume(self):
        records = {}

        def backend(data, scope, decrypt=False):
            if decrypt:
                return records[scope, data]
            blob = os.urandom(32)
            records[scope, blob] = data
            return blob

        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, "home", return_value=Path(tmp).resolve()), patch(
                "skill_vault.crypt", backend), patch.dict(os.environ, SKILL_NO_VAULT="0"), patch(
                "controller.sys.stdin.isatty", return_value=True), patch("controller.sys.stdout.isatty", return_value=True), patch(
                "controller.input", side_effect=["user", "SAVE", "", "U"]), patch(
                "controller.hidden", return_value="dummy-token") as hidden:
            for _ in range(2):
                c = controller.Controller("http://example.org:8080")
                c.http_opt_in = True
                with patch.object(c, "read", return_value={"authenticated": True}), patch.object(c, "health", return_value={}):
                    c.login()
            hidden.assert_called_once()
            files = list(Path(tmp).rglob("*.cred"))
            self.assertEqual(len(files), 1)
            self.assertNotIn(b"dummy-token", files[0].read_bytes())

    @patch("controller.sys.stdin.isatty", return_value=True)
    @patch("skill_vault.Vault")
    def test_http_requires_session_consent_before_vault(self, factory, tty):
        c = controller.Controller("http://example.org:8080/ci")
        with self.assertRaises(controller.Problem):
            c.login()
        factory.assert_not_called()
        c.http_opt_in = True
        vault = factory.return_value
        vault.choose.return_value = ("user", "dummy-token")
        with patch.object(c, "read", return_value={"authenticated": True}), patch.object(
                c, "health", return_value={}), patch("controller.hidden") as hidden:
            c.login()
            hidden.assert_not_called()
        self.assertEqual(factory.call_args.args[1], "http://example.org:8080/ci")
        vault.verified.assert_called_once_with("user", "dummy-token")
        with self.assertRaises(controller.Problem):
            controller.Controller(c.url).login()
        vault.choose.assert_called_once()


    @patch("controller.sys.stdin.isatty", return_value=True)
    @patch("skill_vault.Vault")
    def test_login(self, factory, tty):
        v = factory.return_value
        v.choose.return_value = ("user", "dummy-token")
        c = controller.Controller("https://example.org")
        with patch.object(c, "read") as read, patch.object(c, "health", return_value={}):
            read.return_value = {"authenticated": False}
            with self.assertRaises(controller.Problem):
                c.login()
            v.verified.assert_not_called()
            self.assertIsNone(c.auth)
            read.return_value = {"authenticated": True}
            c.login()
            v.verified.assert_called_once_with("user", "dummy-token")
