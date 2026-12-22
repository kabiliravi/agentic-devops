"""Exercise the transport without a network connection or package manager."""
import io
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import target

ROOT = Path(__file__).resolve().parents[1]
DOCKER = ROOT/'containers/docker-setup'
JAVA = ROOT/'frameworks/java'
PYTHON = ROOT/'frameworks/python'


class TargetTests(unittest.TestCase):
    def test_validated_ssh(self):
        args = target.connection('lab.example', '2222', 'operator')
        self.assertIn('StrictHostKeyChecking=yes', args)
        self.assertIn('ForwardAgent=no', args)
        self.assertEqual(args[-3:], ['-l', 'operator', 'lab.example'])
        for host, port, user in [('-V','22','u'), ('lab','65536','u'), ('lab','22','-l'),
                                 ('lab;echo','22','u'), ('lab','-1','admin')]:
            with self.assertRaises(ValueError):
                target.connection(host, port, user)

    def test_windows_and_linux(self):
        with patch('target.probe', side_effect=['', 'Microsoft Windows [Version]', 'LAB']):
            self.assertEqual(target.identify([]), ('Windows', 'LAB'))
        with patch('target.probe', side_effect=['Linux', 'vm']):
            self.assertEqual(target.identify([]), ('Linux', 'vm'))
        with patch('target.interactive') as session:
            target.bootstrap([], 'Windows', PYTHON)
            self.assertIn('powershell.exe', session.call_args.args[1])
            target.bootstrap([], 'Linux', PYTHON)
            self.assertIn('sh -c', session.call_args.args[1])

    def test_host_mismatch(self):
        with patch('shutil.which', return_value='ssh'), patch('builtins.input', side_effect=[
                '', '', 'build', 'different']), patch('target.identify', return_value=('Linux','vm')) as check, \
                patch('target.transfer') as transfer, patch('target.bootstrap') as bootstrap:
            target.remote(DOCKER, 'jenkins.example')
            self.assertEqual(check.call_args.args[0][-1], 'jenkins.example')
            transfer.assert_not_called()
            bootstrap.assert_not_called()

    def test_no_local_fallback(self):
        with patch('builtins.input', return_value='S'), patch('target.remote', side_effect=ConnectionError), \
                patch('target.transfer') as local, patch('sys.argv', ['cli.py']):
            target.select_target(DOCKER/'scripts/cli.py', local)
            local.assert_not_called()

    def test_bootstrap_then_recheck(self):
        with patch('shutil.which', return_value='ssh'), patch('builtins.input', side_effect=[
                '', '', 'build', 'vm', 'SETUP']), patch('target.identify', return_value=('Linux','vm')), \
                patch('target.interpreter', side_effect=[None,'python3']), \
                patch('target.transfer') as transfer, patch('target.bootstrap') as bootstrap:
            target.remote(JAVA, 'jenkins.example')
            bootstrap.assert_called_once()
            transfer.assert_called_once()
            self.assertEqual(transfer.call_args.args[-1], JAVA)

    def test_packaged_execution(self):
        # Execute the actual upload and run commands as isolated child processes.
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, HOME=tmp, USERPROFILE=tmp, TEMP=tmp, TMP=tmp, TMPDIR=tmp)
            def simulate(ssh, command, data=None):
                code = command.split('"')[1]
                result = subprocess.run([sys.executable,'-I','-B','-c',code], input=data or b'X\n',
                                        capture_output=True, timeout=12, env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                if data is None:
                    self.assertIn(b'[X]', result.stdout)
                    self.assertNotIn(b'Target >', result.stdout)
                return result.stdout.decode().strip()

            for leaf in (JAVA, DOCKER):
                with zipfile.ZipFile(io.BytesIO(target.bundle(leaf))) as archive:
                    self.assertIn('scripts/cli.py', archive.namelist())
                    self.assertFalse(any('test_' in path for path in archive.namelist()))
                with patch('target.probe', side_effect=simulate), patch('target.interactive', side_effect=simulate):
                    target.transfer([], 'python', socket.gethostname(), leaf)
                self.assertFalse(list(Path(tmp).glob('.skill-*.zip')))
                self.assertFalse(list(Path(tmp).glob('skill-run-*')))

    def test_failed_upload_stops(self):
        with patch('target.probe', return_value=''), patch('target.interactive') as session:
            with self.assertRaises(ConnectionError):
                target.transfer([], 'python', 'lab', JAVA)
            session.assert_not_called()

    def test_portable_targets(self):
        for leaf in (JAVA, PYTHON, DOCKER):
            self.assertEqual((leaf/'scripts/target.py').read_bytes(), Path(target.__file__).read_bytes())
