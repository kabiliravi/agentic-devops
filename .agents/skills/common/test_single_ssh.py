"""One-login transport tests. Never contact an SSH server."""
import base64
import io
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch
import zipfile

import target
import skill_ui


class SessionTests(unittest.TestCase):
    def test_hostname_suggestion(self):
        with patch.object(skill_ui,"TTY",True), patch("sys.stdin.isatty",return_value=True), \
                patch("sys.stdout.isatty",return_value=True), patch.object(skill_ui,"key",side_effect=["ENTER","v","TAB","ENTER"]):
            self.assertEqual(target.prompt_value("Verify","vm01",confirm=True),"")
            self.assertEqual(target.prompt_value("Verify","vm01",confirm=True),"vm01")

    def test_handshake(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive,"w") as z:
            z.writestr("scripts/cli.py","# fixture")
        for name in ("invalid!", "vm01"):
            proc = MagicMock()
            proc.stdout.readline.side_effect=[b"banner\n", f"SKILL-random {name}\n".encode()]
            proc.wait.return_value=0
            ssh=target.connection("lab","22","operator")
            with (patch.object(target,"bundle",return_value=archive.getvalue()),
                  patch.object(target.secrets,"token_hex",return_value="random"),
                  patch.object(target,"prompt_value",side_effect=AssertionError("unexpected prompt")),
                  patch.object(target,"relay") as relay,
                  patch.object(target.subprocess,"Popen") as popen):
                popen.return_value.__enter__.return_value=proc
                if name=="invalid!":
                    with self.assertRaises(ValueError):
                        target.ssh_session(ssh,Path("sample"))
                    proc.stdin.write.assert_not_called()
                    relay.assert_not_called()
                    continue
                target.ssh_session(ssh,Path("sample"))
                popen.assert_called_once()
                relay.assert_called_once_with(proc)
                data=proc.stdin.write.call_args.args[0]
                self.assertEqual(base64.b64decode(data),archive.getvalue())
                command=popen.call_args.args[0][-1]
                program=base64.b64decode(command.split("'")[1])
                self.simulate_receiver(program,data,0)
                self.simulate_receiver(program,base64.b64encode(b"wrong"),"Transfer or host verification failed.")

    def simulate_receiver(self,program,body,status):
        def child(args, cwd, env):
            self.assertTrue((cwd/"scripts/cli.py").is_file())
            self.assertEqual(args[-1],"--on-target")
            self.assertEqual(env["SKILL_REMOTE_STAGE"],"1")
            return 0
        fake=MagicMock()
        with (patch.dict("sys.modules",{key:fake for key in ("termios","tty","fcntl")}),
              patch("platform.system",return_value="Linux"),
              patch("socket.gethostname",return_value="vm01"),
              patch("sys.stdin") as stdin, patch("subprocess.call",side_effect=child) as run,
              self.assertRaises(SystemExit) as stop):
            stdin.buffer=io.BytesIO(body)
            exec(program,{})
        self.assertEqual(stop.exception.code,status)
        self.assertEqual(run.call_count,int(status==0))
        fake.tcsetattr.assert_called_once()

    def test_default_and_key_routes(self):
        for mode in ("S", "K", "U", "W", "V"):
            with (self.subTest(mode=mode),
                  patch("sys.argv", ["cli.py"]),
                  patch("sys.stdin.isatty", return_value=False),
                  patch("shutil.which", return_value="ssh"),
                  patch("builtins.input", side_effect=[mode, __file__]),
                  patch.object(target, "prompt_value", side_effect=["lab", "2222", "operator"]),
                  patch.object(target, "saved_target", return_value={}),
                  patch.object(target, "checkpoint") as save,
                  patch.object(target, "identify") as probe,
                  patch.object(target, "ssh_session") as session):
                target.select_target("mongodb/scripts/cli.py", MagicMock())
                probe.assert_not_called()
                session.assert_called_once()
                self.assertEqual(session.call_args.kwargs.get("windows", False), mode in ("W", "V"))
                self.assertEqual("-i" in session.call_args.args[0], mode in ("K", "V"))
                self.assertEqual(save.call_args.args[2], mode)

    def test_windows_handshake(self):
        proc = MagicMock()
        proc.stdout.readline.return_value = b"SKILL-fixed vm01\r\n"
        proc.wait.return_value = 0
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("scripts/cli.py", "# fixture")
        with (patch.object(target, "bundle", return_value=archive.getvalue()),
              patch.object(target.secrets, "token_hex", return_value="fixed"),
              patch.object(target, "prompt_value", side_effect=AssertionError("unexpected prompt")),
              patch.object(target, "relay"),
              patch.object(target.subprocess, "Popen") as popen):
            popen.return_value.__enter__.return_value = proc
            target.ssh_session(target.connection("lab","22","operator"), Path("sample"), windows=True)
            popen.assert_called_once()
            command = popen.call_args.args[0][-1]
            self.assertTrue(command.startswith("python -I"))
            program = base64.b64decode(command.split("'")[1])
        console = MagicMock()
        console.getwch.side_effect = iter(proc.stdin.write.call_args.args[0].decode())
        with (patch.dict("sys.modules", {"msvcrt": console}),
              patch("platform.system", return_value="Windows"),
              patch("socket.gethostname", return_value="vm01"),
              patch("subprocess.call", return_value=0) as child,
              self.assertRaises(SystemExit) as stop):
            exec(program, {})
        self.assertEqual(stop.exception.code, 0)
        child.assert_called_once()
