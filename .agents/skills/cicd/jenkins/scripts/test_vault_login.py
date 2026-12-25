# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from unittest.mock import patch
import controller


class LoginTests(unittest.TestCase):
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
