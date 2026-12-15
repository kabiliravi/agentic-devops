import subprocess
import unittest
from unittest.mock import patch

import application_health as h


class Health(unittest.TestCase):
    @patch("application_health.subprocess.run")
    def test_clients(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, b"agentic-ready\n")
        self.assertTrue(h.ssh("guest"))
        self.assertIn("-oStrictHostKeyChecking=yes", run.call_args.args[0])
        run.return_value.stdout = b"1\n"
        for kind in ("pg", "mysql"):
            self.assertTrue(h.database(kind, "health"))
            self.assertIn("SELECT 1", " ".join(run.call_args.args[0]))
        run.return_value.stdout = b"0"
        self.assertFalse(h.database("pg", "health"))
        with self.assertRaises(ValueError):
            h.ssh("-bad")

    @patch("application_health.http.client.HTTPSConnection")
    def test_web(self, client):
        response = client.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b"Webmin"
        self.assertTrue(h.web("https://test.invalid", "Webmin", True))
        self.assertEqual(client.call_args.args[1], 10000)
        self.assertFalse(h.web("https://test.invalid", "missing"))
        response.status = 302
        self.assertFalse(h.check("site", h.web, "https://test.invalid", ""))
        for url in ("http://test.invalid", "https://user:pass@test.invalid", "https://test.invalid/?x=1"):
            with self.assertRaises(ValueError):
                h.web(url, "", True)

    @patch("builtins.input", side_effect=["CHECK", "", "", "", "", ""])
    def test_skips(self, ask):
        self.assertEqual(h.main(), 2)

    @patch("application_health.check", return_value=True)
    @patch("builtins.input", side_effect=["CHECK", "guest", "https://admin", "Login",
           "https://site", "Welcome", "", "pg", "test", "", "https://app", "healthy", ""])
    def test_flow(self, ask, check):
        self.assertEqual(h.main(), 0)
        self.assertEqual(check.call_count, 5)

    def test_ssh_target(self):
        self.assertEqual(h.ssh_target("operator@server.example"), "operator@server.example")
        for value in ("-oProxyCommand=test", "test@user@host", "host; command", "host name"):
            with self.assertRaises(ValueError):
                h.ssh_target(value)
        self.assertIn("-oStrictHostKeyChecking=yes", h.ssh_options(True))
        self.assertIn("-oBatchMode=no", h.ssh_options(True))

    def test_guest_availability_multiple_apps(self):
        answers = ["CHECK", "guest", "https://guest.invalid", "Webmin",
                   "https://app.invalid", "ready", "https://other.invalid", "ok", ""]
        with patch("builtins.input", side_effect=answers), patch.object(h, "check", return_value=True) as probe:
            self.assertEqual(h.main(availability=True), 0)
        self.assertEqual([item.args[0] for item in probe.call_args_list],
                         ["SSH", "Webmin #1", "Application #1", "Application #2"])
        self.assertTrue(probe.call_args_list[1].args[-1])

    def test_guest_availability_skips_and_failure(self):
        for result, expected in ((True, 2), (False, 1)):
            with patch("builtins.input", side_effect=["CHECK", "guest", "", ""]), patch.object(h, "check", return_value=result):
                self.assertEqual(h.main(availability=True), expected)
