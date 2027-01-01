# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import os
import secrets
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from skill_vault import Vault, crypt


class CredentialTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for mock in (patch.object(Path, "home", return_value=Path(folder.name).resolve()),
                     patch.object(sys.stdin, "isatty", return_value=True),
                     patch.object(sys.stdout, "isatty", return_value=True),
                     patch.dict(os.environ, SKILL_NO_VAULT="0")):
            mock.start()
            self.addCleanup(mock.stop)

    def test_lifecycle(self):
        records = {}

        def backend(data, scope, decrypt=False):
            if decrypt:
                return records[scope, data]
            key = secrets.token_bytes(32)
            records[scope, key] = data
            return key

        def login(*answers):
            return Vault("test", "host", Mock(side_effect=answers))

        with patch("skill_vault.crypt", backend):
            v = login("SAVE","")
            self.assertIsNone(v.choose())
            v.verified("user", "dummy-token")
            self.assertNotIn(b"dummy-token", v.path.read_bytes())
            self.assertIsNone(Vault("test", "other").choose())
            self.assertIsNone(login("N").choose())
            self.assertEqual(login("").choose(), ("user", "dummy-token"))
            v = login("O")
            v.choose()
            v.verified("other", "once")
            self.assertEqual(login("U").choose(), ("user", "dummy-token"))
            v = login("N","")
            v.choose()
            v.verified("user", "new")
            self.assertEqual(login("U").choose(), ("user", "new"))
            with patch.dict(os.environ, SKILL_NO_VAULT="1"):
                self.assertIsNone(login().choose())
            login("F", "FORGET").choose()
            self.assertFalse(v.path.exists())

    def test_unavailable(self):
        v = Vault("test", "host", Mock(side_effect=["SAVE",""]))
        v.choose()
        with patch("skill_vault.crypt", side_effect=OSError):
            v.verified("user", "dummy-token")
        self.assertFalse(v.path.exists())

    def test_native(self):
        scope = "a" * 64
        try:
            encrypted = crypt(b"dummy-token", scope)
        except OSError:
            self.skipTest("User encryption unavailable")
        self.assertNotIn(b"dummy-token", encrypted)
        self.assertEqual(crypt(encrypted, scope, True), b"dummy-token")
        with self.assertRaises(OSError):
            crypt(encrypted, "b" * 64, True)
