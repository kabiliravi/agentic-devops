# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import unittest
from unittest.mock import Mock, patch
from pathlib import Path
import ssh_probe
import ssh_access as access


class Enrollment(unittest.TestCase):
    def test_account_and_operator(self):
        for operator in ("","helper"):
            run = Mock(return_value=Mock(returncode=0))
            access.authorize("release@host.example","ssh-ed25519 AAAA","fp",
                ask=Mock(side_effect=[operator,""]),confirm=Mock(),port="2222",run_external=run)
            args = run.call_args.args[0]
            self.assertEqual(args[-2],(operator or "release")+"@host.example")
            self.assertEqual("sudo -H -u release" in args[-1],bool(operator))
            self.assertIn("chmod 600 authorized_keys",args[-1])
            self.assertIn("2222",args)

    def test_current_login_menu(self):
        for choice in ("D","K","0"):
            run = Mock(return_value=Mock(returncode=0))
            prompt = Mock(side_effect=["operator",str(Path(__file__).resolve())])
            def install():
                access.authorize("deploy@host.example","ssh-ed25519 AAAA","fp",
                    ask=prompt,confirm=Mock(),menu=Mock(return_value=choice),run_external=run)
            if choice=="0":
                self.assertRaises(access.AccessError,install)
                run.assert_not_called()
                continue
            install()
            args=run.call_args.args[0]
            self.assertEqual(prompt.call_count,2 if choice=="K" else 1)
            self.assertEqual("-i" in args,choice=="K")
            self.assertEqual(args[-2],"operator@host.example")
            self.assertNotIn(str(Path(__file__).resolve()),args[-1])

    def test_strict_and_key_only(self):
        run=Mock(return_value=Mock(returncode=0))
        access.connect("deploy@192.0.2.10","hostname",Path("key"),port="2200",run_external=run)
        for arg in ("2200","BatchMode=yes","StrictHostKeyChecking=yes","IdentityAgent=none","IdentitiesOnly=yes"):
            self.assertIn(arg,run.call_args.args[0])

    def test_invalid_input(self):
        for target,port in [("-o@host","22"),("a@host;cmd","22"),("a@host","0"),("a@host","65536")]:
            with self.assertRaises(access.AccessError):
                access.validate(target,port)

    def test_probe(self):
        body=ssh_probe.pipeline("linux","registry.example/ci:1","deploy@host.example","2222","release-id","host key")
        for token in ("ssh -p 2222","scp -P 2222","deploy@host.example","release-id","trap cleanup","StrictHostKeyChecking=yes","docker.image"):
            self.assertIn(token,body)
        for token in ("systemctl","checkout","StrictHostKeyChecking no"):
            self.assertNotIn(token,body)

    def test_portable(self):
        folder=Path(__file__).resolve().parents[3]
        for file in (folder/"common/ssh_access.py", folder/"onprem/linux-server-admin/scripts/ssh_access.py"):
            if file.exists():
                self.assertEqual(file.read_bytes(),Path(access.__file__).read_bytes())

    def test_linux_existing(self):
        ui=Mock()
        ui.ask.side_effect=["T","host.example","deploy","2200","/tmp/key","TEST deploy@host.example:2200"]
        with patch.object(access,"identity",return_value=(b"test","public","fp")), patch.object(
                access,"connect") as ssh,patch.object(access,"authorize") as change:
            access.linux(Mock(UI=Mock(return_value=ui)))
            change.assert_not_called()
            self.assertEqual(ssh.call_args.args[0],"deploy@host.example")
            self.assertEqual(ssh.call_args.kwargs["port"],"2200")

    def test_linux_authorize_existing(self):
        ui=Mock()
        ui.ask.side_effect=["A","host.example","release","22","/tmp/key","TEST release@host.example:22"]
        with patch.object(access,"generate") as generate, patch.object(access,"identity",return_value=(b"private","public","fp")), patch.object(
                access,"connect"),patch.object(access,"authorize") as change:
            access.linux(Mock(UI=Mock(return_value=ui)))
            generate.assert_not_called()
            self.assertEqual(change.call_args.args,("release@host.example","public","fp"))
