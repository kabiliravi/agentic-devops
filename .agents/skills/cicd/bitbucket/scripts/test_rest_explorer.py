# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch
import rest_explorer as api


class ExplorerTests(unittest.TestCase):
    def setUp(self):
        self.ui = Mock(data={}, api=None)
        self.ui.remember.side_effect = self.ui.data.__setitem__
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.route = ("PUT", "/resource", {}, [])

    def run_call(self, verified=True):
        return api.execute(self.ui, "Basic fixture", "fixture", self.route, {}, verified)

    def test_catalog(self):
        doc = {"paths": {"/repositories/{workspace}": {
            "get": {"x-atlassian-auth-types": ["api-token"]},
            "post": {"x-atlassian-auth-types": ["forge-oauth2"]},
            "delete": {"deprecated": True}}}}
        routes = list(api.operations(doc))
        self.assertEqual(len(routes), 1)
        self.ui.menu.return_value = "A"
        self.ui.ask.side_effect = ["repositories", "team", '{"pagelen":10}']
        route = api.select(self.ui, routes)
        self.assertEqual(api.build_path(self.ui, route[1], {}, []), "/2.0/repositories/team?pagelen=10")

    def test_redirect_and_foreign_origin(self):
        with patch("http.client.HTTPSConnection") as client:
            with self.assertRaises(api.KeyProblem):
                api.fetch("invalid.example", "GET", "/2.0/user", "Basic fixture")
            client.assert_not_called()
            client.return_value.getresponse.return_value.status = 302
            with self.assertRaises(api.KeyProblem):
                api.fetch(api.HOST, "GET", "/2.0/user", "Basic fixture")
            client.return_value.request.assert_called_once()
        with self.assertRaises(api.KeyProblem):
            api.next_page("https://invalid.example/2.0/user?page=2", "/2.0/user")

    def test_cancel_or_unverified(self):
        with patch.object(api, "fetch") as fetch:
            with self.assertRaises(api.KeyProblem):
                self.run_call(False)
            self.ui.ask.side_effect = ["", "{}", "no"]
            self.assertFalse(self.run_call())
            fetch.assert_not_called()

    def test_interrupted_write(self):
        self.ui.ask.side_effect = ["", "{}", "PUT /2.0/resource"]
        with patch.object(api, "fetch", side_effect=api.KeyProblem("timeout")) as fetch:
            for _ in range(2):
                with self.assertRaises(api.KeyProblem):
                    self.run_call()
            fetch.assert_called_once()
        self.assertEqual(self.ui.data, {"rest_pending": "PUT"})

    def test_readback(self):
        self.ui.ask.side_effect = ["", '{"name":"demo"}', "PUT /2.0/resource", "G"]
        with patch.object(api, "fetch", return_value=(200, {"name": "demo"})) as fetch:
            self.assertTrue(self.run_call())
            self.assertEqual([x.args[1] for x in fetch.call_args_list], ["PUT", "GET"])
        self.assertIn("rest_pending", self.ui.data)

    def test_saved_login_and_next_page(self):
        self.ui.menu.side_effect = ["I", "T"]
        self.ui.ask.side_effect = ["-", "", "N"]
        with patch.object(api, "Vault") as vault, patch.object(api, "fetch") as fetch:
            vault.return_value.choose.return_value = ("user@example.org", "fixture")
            fetch.side_effect = [(200, {"next":"https://api.bitbucket.org/2.0/user?page=2"}),
                                 (200, {"name":"fixture", "token":"private-value"})]
            api.launch(self.ui)
            vault.return_value.verified.assert_called_once()
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(fetch.call_args.args[2], "/2.0/user?page=2")
        for value in ("fixture", "private-value"):
            self.assertNotIn(value, self.output.getvalue())

    def test_workspace_shortcut(self):
        self.ui.menu.side_effect = ["W", "T"]
        self.ui.ask.side_effect = ["-", ""]
        with patch.object(api, "Vault") as vault, patch.object(api, "fetch") as fetch:
            vault.return_value.choose.return_value = ("user@example.org", "fixture")
            fetch.return_value = 200, {"values": [{"workspace": {"slug": "team-demo"},
                                                    "administrator": False}]}
            api.launch(self.ui)
            fetch.assert_called_once()
            self.assertEqual(fetch.call_args.args[:3], ("api.bitbucket.org", "GET", "/2.0/user/workspaces"))
        for field in ("team-demo", "administrator", "read:workspace:bitbucket"):
            self.assertIn(field, self.output.getvalue())

    def test_query_credentials_blocked(self):
        self.ui.ask.return_value = '{"access_token":"fixture"}'
        with self.assertRaises(api.KeyProblem):
            api.build_path(self.ui, "/user", {}, [])
