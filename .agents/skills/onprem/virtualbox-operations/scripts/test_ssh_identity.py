import unittest
from pathlib import Path
import tempfile
from ssh_identity import login_options


class LoginTests(unittest.TestCase):
    def test_explicit_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            key = Path(tmp)/"test key"
            key.touch()
            self.assertEqual(login_options(str(key)), ["-i", str(key.resolve()), "-o", "IdentitiesOnly=yes"])
            self.assertEqual(login_options(""), [])
            public = key.with_suffix(".pub")
            public.touch()
            with self.assertRaises(ValueError):
                login_options(str(public))
