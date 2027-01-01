import io
import os
import threading
import time
import unittest
from unittest.mock import patch
import skill_progress as progress


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.out = io.StringIO()
        self.out.isatty = lambda: True
        for p in (patch.object(progress.sys,'stdout',self.out),patch.object(progress.sys,'stdin',self.out),
                  patch.dict(os.environ,TERM='xterm',SKILL_NO_SPINNER='0')):
            p.start()
            self.addCleanup(p.stop)

    def test_slow_failure_and_nested_cleanup(self):
        with self.assertRaises(KeyboardInterrupt):
            with progress.busy('Connecting'):
                with progress.busy('nested'):
                    time.sleep(.53)
                    raise KeyboardInterrupt
        self.assertIn('| Connecting',self.out.getvalue())
        self.assertIn('/ Connecting',self.out.getvalue())
        self.assertNotIn('nested',self.out.getvalue())
        self.assertTrue(self.out.getvalue().endswith('\r'))
        self.assertFalse(any(t.name=='skill-progress' for t in threading.enumerate()))

    def test_quiet_paths(self):
        with progress.busy('fast'):
            pass
        self.out.isatty = lambda: False
        with progress.busy('redirected',prompt=True):
            pass
        self.assertEqual(self.out.getvalue(),'')

    def test_native_password_prompt(self):
        with patch.object(progress,'_interactive',return_value=False):
            with progress.busy('SSH',prompt=True):
                self.out.write('Password: ')
                time.sleep(.35)
        self.assertTrue(self.out.getvalue().endswith('Password: '))
