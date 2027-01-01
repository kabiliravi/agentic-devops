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
    def test_nested_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"nested key"
            path.touch()
            args = target.connection("host", "22", "user", path)
            self.assertEqual(args[args.index("-i")+1], str(path.resolve()))
            self.assertIn("IdentitiesOnly=yes", args)
            self.assertIn("StrictHostKeyChecking=yes", args)
            with self.assertRaises(ValueError):
                target.connection("host", "22", "user", path.with_suffix(".pub"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = patch("pathlib.Path.home", return_value=Path(tmp.name))
        home.start()
        self.addCleanup(home.stop)

    def test_target_order(self):
        import skill_ui
        for mode, label in [('', ''), ('L', 'local'), ('S', 'Linux SSH'), ('K', 'Linux SSH'),
                            ('W', 'Windows SSH'), ('V', 'Windows SSH'), ('B', 'Bootstrap SSH')]:
            saved = dict(mode=mode, host='lab.example', port='22') if mode else {}
            with self.subTest(mode=mode), patch.object(target, 'saved_target', return_value=saved), \
                    patch.object(sys.stdin, 'isatty', return_value=True), \
                    patch.object(sys.stdout, 'isatty', return_value=True), \
                    patch.object(skill_ui, 'menu_key', return_value='X') as menu:
                target.select_target(JAVA/'scripts/cli.py', lambda: None)
                rows = menu.call_args.args[1]
                expected = ['R', 'L', 'S'] if mode else ['L', 'S']
                self.assertEqual([r[0] for r in rows[:len(expected)]], expected)
                if mode:
                    self.assertIn('Resume '+label, rows[0][2])

    def test_validated_ssh(self):
        args = target.connection('lab.example', '2222', 'operator')
        self.assertIn('StrictHostKeyChecking=yes', args)
        self.assertIn('ForwardAgent=no', args)
        self.assertEqual(args[-3:], ['-l', 'operator', 'lab.example'])
        for host, port, user in [('-V','22','u'), ('lab','65536','u'), ('lab','22','-l'),
                                 ('lab;echo','22','u'), ('lab','-1','admin')]:
            with self.assertRaises(ValueError):
                target.connection(host, port, user)

    def test_first_contact_requires_interactive_confirmation(self):
        ssh = target.connection('lab', '2222', 'operator')
        for tty in (True, False):
            with patch('sys.stdin.isatty', return_value=tty), patch('sys.stderr.isatty', return_value=True), \
                    patch('target.probe', side_effect=['Linux','vm']) as probe:
                target.identify(ssh)
            initial, next_call = probe.call_args_list
            mode = 'ask' if tty else 'yes'
            self.assertIn('StrictHostKeyChecking='+mode, initial.args[0])
            self.assertIn('StrictHostKeyChecking=yes', next_call.args[0])
            self.assertIn('StrictHostKeyChecking=yes', ssh)
            self.assertNotIn('StrictHostKeyChecking=ask', ssh)

    def test_key_rejection_stops_before_setup(self):
        with patch('shutil.which', return_value='ssh'), patch('sys.stdin.isatty',return_value=True), \
                patch('sys.stderr.isatty',return_value=True), \
                patch('builtins.input',side_effect=['','','operator','']), \
                patch('target.run_ssh',return_value=subprocess.CompletedProcess([],255)) as ssh, \
                patch('target.transfer') as transfer, patch('target.bootstrap') as bootstrap:
            target.remote(DOCKER,'lab', mode='B')
            ssh.assert_called_once()
            self.assertIn('StrictHostKeyChecking=ask',ssh.call_args.args[0])
            transfer.assert_not_called()
            bootstrap.assert_not_called()

    def test_ssh_restores_console_on_error(self):
        restore = unittest.mock.Mock()
        with patch('target.console_modes',return_value=[(restore,17,7)]), \
                patch('subprocess.run',side_effect=subprocess.TimeoutExpired('ssh',1)), \
                self.assertRaises(subprocess.TimeoutExpired):
            target.run_ssh(['ssh'])
        restore.assert_called_once_with(17,7)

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

    def test_bootstrap_uses_detected_name(self):
        with patch('shutil.which', return_value='ssh'), patch('builtins.input', side_effect=[
                '', '', 'build']), patch('target.interpreter',return_value='python3'), patch('target.identify', return_value=('Linux','vm')) as check, \
                patch('target.transfer') as transfer, patch('target.bootstrap') as bootstrap:
            target.remote(DOCKER, 'jenkins.example', mode='B')
            self.assertEqual(check.call_args.args[0][-1], 'jenkins.example')
            self.assertEqual(transfer.call_args.args[2],'vm')
            bootstrap.assert_not_called()

    def test_no_local_fallback(self):
        with patch('builtins.input', return_value='S'), patch('target.remote', side_effect=ConnectionError), \
                patch('target.transfer') as local, patch('sys.argv', ['cli.py']):
            target.select_target(DOCKER/'scripts/cli.py', local)
            local.assert_not_called()

    def test_bootstrap_then_recheck(self):
        with patch('shutil.which', return_value='ssh'), patch('builtins.input', side_effect=[
                '', '', 'build', 'SETUP']), patch('target.identify', return_value=('Linux','vm')), \
                patch('target.interpreter', side_effect=[None,'python3']), \
                patch('target.transfer') as transfer, patch('target.bootstrap') as bootstrap:
            target.remote(JAVA, 'jenkins.example', mode='B')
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
                    self.assertIn('scripts/skill_ai.py', archive.namelist())
                    self.assertIn('scripts/skill_vault.py', archive.namelist())
                    self.assertIn('SKILL.md', archive.namelist())
                    self.assertIn('README.md', archive.namelist())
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

class RepairTransport(unittest.TestCase):
    def test_bind_hints(self):
        import io
        import os
        import zipfile
        from pathlib import Path
        from unittest.mock import patch
        import target
        folder = Path(__file__).resolve().parents[1]/"containers/docker-setup"
        with patch.dict(os.environ, {"SKILL_BIND_HINTS":'{"host":"demo.test"}'}):
            with zipfile.ZipFile(io.BytesIO(target.bundle(folder))) as archive:
                self.assertEqual(archive.read("bind-hints.json"), b'{"host": "demo.test"}')
            import json
            hints={"host":"demo.test","fingerprint":"SHA256:"+"+"*43}
            os.environ["SKILL_BIND_HINTS"]=json.dumps(hints)
            with zipfile.ZipFile(io.BytesIO(target.bundle(folder))) as archive:
                self.assertEqual(json.loads(archive.read("bind-hints.json")),hints)
            os.environ["SKILL_BIND_HINTS"]='{"approval":"INSTALL"}'
            with self.assertRaises(ValueError):
                target.bundle(folder)
